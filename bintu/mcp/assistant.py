"""User-facing Bintu assistant MCP tool.

Routes validated extraction and knowledge operations to their dedicated
backend services. Extraction remains a public-web capability; knowledge
operations are scoped to the authenticated Supabase user.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from types import SimpleNamespace
from typing import Any, Literal

from fastapi import HTTPException, Request
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from bintu.access.models import AccessContext
from bintu.api.dependencies import (
    authenticate_principal,
    authorize_access,
    require_access_context,
)
from bintu.errors.tool_errors import ToolError, build_mcp_tool_error_result, retry_policy_for_code
from bintu.mcp.schemas import TOOL_NAME
from bintu.metering.enforcement import enforce_entitlement
from bintu.metering.models import UsageEvent
from bintu.metering.service import queue_usage_event
from bintu.rag.answer_factory import build_rag_answer_service
from bintu.rag.ingestion_workflow import ingest_public_knowledge
from bintu.rag.refresh_workflow import refresh_user_knowledge
from bintu.rag.supabase import (
    SupabaseDocumentDeletionRepository,
    SupabaseDocumentDetailRepository,
    SupabaseDocumentRepository,
)
from bintu.settings import Settings

CHAT_TOOL_NAME = "assist"
CHAT_TOOL_TITLE = "Bintu Assist"

CHAT_TOOL_DESCRIPTION = (
    "Conversational assistant for public web research and user-owned "
    "document Q&A. Accepts a natural-language request and determines whether "
    "to scrape, add, list, inspect, refresh, or delete a knowledge-base "
    "document, or answer a question from one. Deletion requires explicit "
    "confirmation."
)

CHAT_TOOL_ANNOTATIONS = {
    "title": CHAT_TOOL_TITLE,
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": False,
    "openWorldHint": True,
}


class ChatArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None


CHAT_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "message": {
            "type": "string",
            "minLength": 1,
            "maxLength": 4000,
            "description": "The user's natural-language request.",
        },
        "session_id": {
            "type": "string",
            "description": "Optional conversation identifier.",
        },
    },
    "required": ["message"],
    "additionalProperties": False,
}


def chat_tool_definition() -> dict[str, Any]:
    return {
        "name": CHAT_TOOL_NAME,
        "title": CHAT_TOOL_TITLE,
        "description": CHAT_TOOL_DESCRIPTION,
        "inputSchema": CHAT_INPUT_SCHEMA,
        "annotations": CHAT_TOOL_ANNOTATIONS,
    }


ASSISTANT_TOOL_NAME = "knowledge"
ASSISTANT_TOOL_TITLE = "Bintu Knowledge"

ASSISTANT_TOOL_DESCRIPTION = (
    "Use Bintu to scrape a public web page, add a public web page to the "
    "signed-in user's knowledge base, or ask a question against a document "
    "in that knowledge base. Use domain=extraction for public scraping. Use "
    "domain=knowledge with action=add_knowledge to ingest a public URL. Use "
    "domain=knowledge with action=ask_knowledge to answer a question from "
    "one user-owned document."
)

ASSISTANT_TOOL_ANNOTATIONS = {
    "title": ASSISTANT_TOOL_TITLE,
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": False,
    "openWorldHint": True,
}


class AssistantArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: Literal["extraction", "knowledge"]
    action: Literal[
        "scrape",
        "add_knowledge",
        "ask_knowledge",
        "manage_knowledge",
    ]
    url: str | None = None
    query: str | None = None
    document_id: str | None = None
    organization_id: str | None = None
    collection_id: str | None = None
    mode: Literal["question", "summary"] = "question"
    operation: Literal["list", "inspect", "refresh", "delete"] | None = None
    confirm: bool = False
    max_tokens: int = Field(default=6000, ge=100, le=50000)
    limit: int = Field(default=5, ge=1, le=20)
    offset: int = Field(default=0, ge=0)

    @field_validator("document_id")
    @classmethod
    def _validate_document_id(cls, value):
        if value is None:
            return value
        try:
            uuid.UUID(str(value))
        except (ValueError, AttributeError, TypeError):
            raise ValueError("document_id must be a valid UUID") from None
        return value
    @model_validator(mode="after")
    def _validate_action(self) -> AssistantArguments:
        if self.url is not None:
            self.url = self.url.strip()
        if self.query is not None:
            self.query = self.query.strip()
        for _field in ("document_id", "organization_id", "collection_id"):
            _value = getattr(self, _field)
            if _value is None:
                continue
            _value = _value.strip()
            setattr(self, _field, _value)
            if _value:
                try:
                    uuid.UUID(_value)
                except ValueError:
                    raise ValueError(f"{_field} must be a valid UUID") from None

        if self.domain == "extraction":
            if self.action != "scrape":
                raise ValueError("extraction supports only action=scrape")
            if not self.url:
                raise ValueError("extraction/scrape requires url")

        if self.domain == "knowledge":
            if self.action == "add_knowledge":
                if not self.url:
                    raise ValueError("add_knowledge requires url")
                return self

            if self.action == "manage_knowledge":
                if self.operation not in {
                    "list",
                    "inspect",
                    "refresh",
                    "delete",
                }:
                    raise ValueError(
                        "manage_knowledge supports only operation=list, "
                        "operation=inspect, operation=refresh, or "
                        "operation=delete"
                    )
                if (
                    self.operation
                    in {
                        "inspect",
                        "refresh",
                        "delete",
                    }
                    and not self.document_id
                ):
                    raise ValueError(f"{self.operation} requires document_id")
                if self.operation == "delete" and not self.confirm:
                    raise ValueError("delete requires confirm=true")
                return self

            if self.action != "ask_knowledge":
                raise ValueError("knowledge supports only action=add_knowledge or action=ask_knowledge")
            if not self.query:
                raise ValueError("ask_knowledge requires query")
            if not self.document_id:
                raise ValueError("ask_knowledge requires document_id")

        return self


ASSISTANT_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "domain": {
            "type": "string",
            "enum": ["extraction", "knowledge"],
            "description": "The Bintu capability to use.",
        },
        "action": {
            "type": "string",
            "enum": [
                "scrape",
                "add_knowledge",
                "ask_knowledge",
                "manage_knowledge",
            ],
            "description": (
                "For extraction, use scrape. For knowledge, use "
                "add_knowledge to ingest a public URL or ask_knowledge to "
                "answer from a user-owned document."
            ),
        },
        "url": {
            "type": "string",
            "description": (
                "Required for extraction/scrape and knowledge/add_knowledge: an absolute public HTTP or HTTPS URL."
            ),
        },
        "query": {
            "type": "string",
            "description": "Required for knowledge/ask_knowledge.",
        },
        "document_id": {
            "type": "string",
            "description": (
                "Required for knowledge/ask_knowledge and knowledge/manage_knowledge with operation=inspect."
            ),
        },
        "organization_id": {
            "type": "string",
            "description": "Optional Bintu organization scope for knowledge access.",
        },
        "collection_id": {
            "type": "string",
            "description": "Optional Bintu collection scope for knowledge access.",
        },
        "mode": {
            "type": "string",
            "enum": ["question", "summary"],
            "default": "question",
            "description": (
                "Use summary for a grounded document summary without lexical term matching."
            ),
        },
        "confirm": {
            "type": "boolean",
            "default": False,
            "description": ("Required and must be true for knowledge/manage_knowledge with operation=delete."),
        },
        "operation": {
            "type": "string",
            "enum": ["list", "inspect", "refresh", "delete"],
            "description": (
                "Required for knowledge/manage_knowledge. Use list to return "
                "the signed-in user's documents, inspect to return one "
                "document's metadata, refresh to re-fetch and update one "
                "document, or delete to remove one document after explicit "
                "confirmation."
            ),
        },
        "max_tokens": {
            "type": "integer",
            "minimum": 100,
            "maximum": 50000,
            "default": 6000,
            "description": "Extraction token budget for extraction/scrape.",
        },
        "limit": {
            "type": "integer",
            "minimum": 1,
            "maximum": 20,
            "default": 5,
            "description": "Maximum number of knowledge chunks or listed documents returned.",
        },
        "offset": {
            "type": "integer",
            "minimum": 0,
            "default": 0,
            "description": "Zero-based offset when listing knowledge documents.",
        },
    },
    "required": ["domain", "action"],
    "additionalProperties": False,
}


def assistant_tool_definition() -> dict[str, Any]:
    return {
        "name": ASSISTANT_TOOL_NAME,
        "title": ASSISTANT_TOOL_TITLE,
        "description": ASSISTANT_TOOL_DESCRIPTION,
        "inputSchema": ASSISTANT_INPUT_SCHEMA,
        "annotations": ASSISTANT_TOOL_ANNOTATIONS,
    }


def _tool_payload(result: dict[str, object]) -> dict[str, object]:
    """Extract a JSON object from an MCP tool result without assuming text encoding."""
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured

    content = result.get("content")
    if isinstance(content, list) and content:
        first = content[0]
        if isinstance(first, dict):
            raw = first.get("text")
            if isinstance(raw, str) and raw.strip():
                try:
                    parsed = json.loads(raw)
                except (TypeError, ValueError):
                    return {}
                if isinstance(parsed, dict):
                    return parsed
    return {}


async def call_chat_tool(
    request: Request,
    settings: Settings,
    request_id: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Handle a natural-language Bintu chat request."""
    try:
        arguments = ChatArguments(**(params.get("arguments") or {}))
    except Exception as error:
        return build_mcp_tool_error_result(
            ToolError(
                code="invalid_arguments",
                message="Invalid assist arguments.",
                hint="Provide a non-empty message.",
                retryable=False,
            )
        )

    message = arguments.message.strip()
    lowered = message.lower()

    url = None
    for token in message.split():
        candidate = token.strip("(),[]{}\"'")
        if candidate.startswith(("http://", "https://")):
            url = candidate
            break

    wants_summary = any(
        phrase in lowered
        for phrase in ("summarize", "summary", "what is this about", "overview")
    )

    if url and wants_summary:
        assistant_params = {
            "arguments": {
                "domain": "knowledge",
                "action": "add_knowledge",
                "url": url,
            }
        }
        ingestion = await call_assistant_tool(
            request,
            settings,
            request_id,
            assistant_params,
        )
        ingestion_payload = _tool_payload(ingestion)
        document_id = ingestion_payload.get("document_id")
        if not document_id:
            return ingestion

        answer_params = {
            "arguments": {
                "domain": "knowledge",
                "action": "ask_knowledge",
                "document_id": document_id,
                "query": "Provide a comprehensive grounded summary of this document.",
                "mode": "summary",
            }
        }
        return await call_assistant_tool(
            request,
            settings,
            request_id,
            answer_params,
        )

    if wants_summary or "uploaded document" in lowered:
        list_params = {
            "arguments": {
                "domain": "knowledge",
                "action": "manage_knowledge",
                "operation": "list",
                "limit": 20,
                "offset": 0,
            }
        }
        listing = await call_assistant_tool(
            request,
            settings,
            request_id,
            list_params,
        )
        listing_payload = _tool_payload(listing)
        documents = listing_payload.get("documents") or []

        if not documents:
            return _tool_result(
                {
                    "message": "Your knowledge base is empty. Provide a public URL to add and summarize.",
                    "requires_user_action": True,
                }
            )

        if len(documents) > 1:
            return _tool_result(
                {
                    "message": "Which document would you like me to summarize?",
                    "documents": [
                        {
                            "document_id": document.get("document_id"),
                            "title": document.get("title"),
                            "canonical_url": document.get("canonical_url"),
                        }
                        for document in documents
                    ],
                    "requires_user_action": True,
                }
            )

        document_id = documents[0]["document_id"]
        answer_params = {
            "arguments": {
                "domain": "knowledge",
                "action": "ask_knowledge",
                "document_id": document_id,
                "query": "Provide a comprehensive grounded summary of this document.",
                "mode": "summary",
            }
        }
        return await call_assistant_tool(
            request,
            settings,
            request_id,
            answer_params,
        )

    wants_ingestion = any(
        phrase in lowered
        for phrase in (
            "add to my knowledge base",
            "add to knowledge base",
            "add this to my knowledge base",
            "ingest into my knowledge base",
            "ingest to my knowledge base",
            "save to my knowledge base",
            "store in my knowledge base",
        )
    )

    if url and wants_ingestion:
        assistant_params = {
            "arguments": {
                "domain": "knowledge",
                "action": "add_knowledge",
                "url": url,
            }
        }
        return await call_assistant_tool(
            request,
            settings,
            request_id,
            assistant_params,
        )

    wants_ingestion = any(
        phrase in lowered
        for phrase in (
            "add to my knowledge base",
            "add to knowledge base",
            "add this to my knowledge base",
            "ingest into my knowledge base",
            "ingest to my knowledge base",
            "save to my knowledge base",
            "store in my knowledge base",
        )
    ) or bool(
        re.search(
            r"\b(?:add|ingest|save|store)\b.*\bto\s+(?:my\s+)?knowledge\s+base\b",
            lowered,
            flags=re.IGNORECASE,
        )
    )

    if wants_ingestion:
        url = _extract_url(message)
        if not url:
            return _tool_result(
                {
                    "message": (
                        "Provide an absolute public HTTP or HTTPS URL to add "
                        "to your knowledge base."
                    ),
                    "requires_user_action": True,
                }
            )

        return await call_assistant_tool(
            request,
            settings,
            request_id,
            {
                "arguments": {
                    "domain": "knowledge",
                    "action": "add_knowledge",
                    "url": url,
                }
            },
        )

    if any(
        phrase in lowered
        for phrase in (
            "list my knowledge base",
            "list my documents",
            "show my knowledge base",
            "show my documents",
            "what documents do i have",
        )
    ):
        return await call_assistant_tool(
            request,
            settings,
            request_id,
            {
                "arguments": {
                    "domain": "knowledge",
                    "action": "manage_knowledge",
                    "operation": "list",
                }
            },
        )

    document_id = _extract_document_id(message)

    wants_inspect = any(
        phrase in lowered
        for phrase in (
            "inspect document",
            "show document details",
            "document details for",
            "inspect knowledge document",
        )
    )

    if wants_inspect:
        if not document_id:
            return _tool_result(
                {
                    "message": "Provide the document ID to inspect.",
                    "requires_user_action": True,
                }
            )

        return await call_assistant_tool(
            request,
            settings,
            request_id,
            {
                "arguments": {
                    "domain": "knowledge",
                    "action": "manage_knowledge",
                    "operation": "inspect",
                    "document_id": document_id,
                }
            },
        )

    wants_refresh = any(
        phrase in lowered
        for phrase in (
            "refresh document",
            "refresh knowledge document",
            "update document from source",
            "re-fetch document",
        )
    )

    if wants_refresh:
        if not document_id:
            return _tool_result(
                {
                    "message": "Provide the document ID to refresh.",
                    "requires_user_action": True,
                }
            )

        return await call_assistant_tool(
            request,
            settings,
            request_id,
            {
                "arguments": {
                    "domain": "knowledge",
                    "action": "manage_knowledge",
                    "operation": "refresh",
                    "document_id": document_id,
                }
            },
        )

    wants_delete = any(
        phrase in lowered
        for phrase in (
            "delete document",
            "remove document",
            "delete from my knowledge base",
            "remove from my knowledge base",
        )
    )

    if wants_delete:
        if not document_id:
            return _tool_result(
                {
                    "message": (
                        "Provide the document ID to delete. Deletion requires "
                        "explicit confirmation."
                    ),
                    "requires_user_action": True,
                }
            )

        if "confirm" not in lowered:
            return _tool_result(
                {
                    "message": (
                        "To permanently delete this document, reply: "
                        f"'Delete document {document_id} and confirm.'"
                    ),
                    "document_id": document_id,
                    "requires_user_action": True,
                }
            )

        return await call_assistant_tool(
            request,
            settings,
            request_id,
            {
                "arguments": {
                    "domain": "knowledge",
                    "action": "manage_knowledge",
                    "operation": "delete",
                    "document_id": document_id,
                    "confirm": True,
                }
            },
        )

    if document_id and any(
        phrase in lowered
        for phrase in (
            "what does document",
            "answer from document",
            "ask about document",
            "query document",
        )
    ):
        query = message
        return await call_assistant_tool(
            request,
            settings,
            request_id,
            {
                "arguments": {
                    "domain": "knowledge",
                    "action": "ask_knowledge",
                    "document_id": document_id,
                    "query": query,
                }
            },
        )

    return _tool_result(
        {
            "message": (
                "I can summarize, explain, or answer questions about a public URL. "
                "I can also answer questions from a document in your knowledge base."
            ),
            "requires_user_action": True,
        }
    )


def _extract_url(message: str) -> str | None:
    markdown_match = re.search(
        r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
        message,
        flags=re.IGNORECASE,
    )
    if markdown_match:
        return markdown_match.group(2).rstrip(".,;:!?")

    match = re.search(r"https?://[^\s<>()\"']+", message, flags=re.IGNORECASE)
    if not match:
        return None
    return match.group(0).rstrip(".,;:!?)]}")


def _extract_document_id(message: str) -> str | None:
    match = re.search(
        r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
        message,
        flags=re.IGNORECASE,
    )
    return match.group(0) if match else None


def _tool_result(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False),
            }
        ],
        "structuredContent": payload,
        "isError": False,
    }


_MANAGE_WRITE_ACTIONS = {"delete": "delete", "refresh": "refresh"}


def _manage_access_action(operation: str | None) -> str:
    """Map a manage_knowledge operation to its access action (write ops are gated)."""
    return _MANAGE_WRITE_ACTIONS.get(operation or "", "access")


async def _resolve_knowledge_access_context(
    request: Request,
    *,
    organization_id: str | None,
    collection_id: str | None,
    action: str = "access",
) -> AccessContext:
    principal = await authenticate_principal(request)
    decision = await authorize_access(
        request,
        principal,
        action=action,
        organization_id=organization_id,
        collection_id=collection_id,
    )
    return require_access_context(decision)


def _timeout_tool_error(operation_label: str) -> dict[str, Any]:
    return _tool_error(
        "knowledge_backend_timeout",
        f"Knowledge {operation_label} timed out while waiting for the backend.",
        "Retry the request or verify Supabase connectivity and database latency.",
    )


def _tool_error(code: str, message: str, hint: str = "") -> dict[str, Any]:
    retryable, retry_with = retry_policy_for_code(code)
    return build_mcp_tool_error_result(
        ToolError(
            code,
            message,
            hint or None,
            retryable=retryable,
            retry_with=retry_with,
        )
    )


async def _call_assistant_tool_impl(
    request: Request,
    settings: Settings,
    request_id: Any,
    params: dict[str, Any],
) -> dict[str, Any]:
    raw_arguments = params.get("arguments") or {}
    if not isinstance(raw_arguments, dict):
        return _tool_error(
            "invalid_arguments",
            "Tool arguments must be an object.",
        )

    try:
        arguments = AssistantArguments.model_validate(raw_arguments)
    except ValueError as error:
        return _tool_error(
            "invalid_arguments",
            str(error),
            "Check the knowledge input schema and retry.",
        )

    if arguments.domain == "knowledge" and arguments.action == "manage_knowledge":
        supabase_client = getattr(request.app.state, "supabase_client", None)
        if supabase_client is None:
            return _tool_error(
                "knowledge_core_unavailable",
                "The knowledge core is not configured.",
                "Use domain=extraction with action=scrape for stateless public extraction, or configure Supabase knowledge storage.",
            )

        try:
            access_context = await _resolve_knowledge_access_context(
                request,
                organization_id=arguments.organization_id,
                collection_id=arguments.collection_id,
                action=_manage_access_action(arguments.operation),
            )
        except TimeoutError:
            return _timeout_tool_error("authentication")
        except HTTPException as error:
            detail = error.detail if isinstance(error.detail, dict) else {}
            return _tool_error(
                str(detail.get("code", "invalid_session")),
                str(detail.get("message", "A valid sign-in session is required.")),
            )

        if arguments.operation == "list":
            repository = SupabaseDocumentRepository(supabase_client)
            try:
                documents, total = await repository.list_documents(
                    access_context=access_context,
                    limit=arguments.limit,
                    offset=arguments.offset,
                )
            except TimeoutError:
                return _timeout_tool_error("document listing")

            return _tool_result(
                {
                    "domain": "knowledge",
                    "action": "manage_knowledge",
                    "operation": "list",
                    "total": total,
                    "limit": arguments.limit,
                    "offset": arguments.offset,
                    "has_more": (arguments.offset + len(documents)) < total,
                    "documents": [
                        {
                            "document_id": document.document_id,
                            "title": document.title,
                            "canonical_url": document.canonical_url,
                            "source_type": document.source_type,
                            "created_at": document.created_at,
                            "updated_at": document.updated_at,
                            "revision_count": document.revision_count,
                        }
                        for document in documents
                    ],
                }
            )

        if arguments.operation == "delete":
            repository = SupabaseDocumentDeletionRepository(supabase_client)
            try:
                deleted = await repository.delete_document(
                    access_context=access_context,
                    document_id=arguments.document_id or "",
                )
            except TimeoutError:
                return _timeout_tool_error("document deletion")

            if not deleted:
                return _tool_error(
                    "document_not_found",
                    "The requested knowledge document was not found.",
                )

            return _tool_result(
                {
                    "domain": "knowledge",
                    "action": "manage_knowledge",
                    "operation": "delete",
                    "document_id": arguments.document_id,
                    "deleted": True,
                }
            )

        if arguments.operation == "refresh":
            try:
                ingested = await refresh_user_knowledge(
                    request=request,
                    settings=settings,
                    access_context=access_context,
                    document_id=arguments.document_id or "",
                )
            except TimeoutError:
                return _timeout_tool_error("document refresh")
            except HTTPException as error:
                detail = error.detail if isinstance(error.detail, dict) else {}
                return _tool_error(
                    str(detail.get("code", "refresh_failed")),
                    str(
                        detail.get(
                            "message",
                            "Unable to refresh the requested document.",
                        )
                    ),
                )

            return _tool_result(
                {
                    "domain": "knowledge",
                    "action": "manage_knowledge",
                    "operation": "refresh",
                    "document_id": ingested.document.document_id,
                    "revision_id": ingested.revision_id,
                    "title": ingested.document.title,
                    "source_url": ingested.revision.source_url,
                    "chunk_count": len(ingested.chunks),
                    "status": "ready",
                }
            )

        repository = SupabaseDocumentDetailRepository(supabase_client)
        try:
            details = await repository.get_document_details(
                access_context=access_context,
                document_id=arguments.document_id or "",
            )
        except TimeoutError:
            return _timeout_tool_error("document inspection")

        if not details:
            return _tool_error(
                "document_not_found",
                "The requested knowledge document was not found.",
            )

        document = details.get("document")
        revision = details.get("revision")
        if not isinstance(document, dict) or not isinstance(revision, dict):
            return _tool_error(
                "document_not_found",
                "The requested knowledge document metadata is incomplete.",
            )
        raw_chunks = details.get("chunks")
        chunks = raw_chunks if isinstance(raw_chunks, list) else []

        return _tool_result(
            {
                "domain": "knowledge",
                "action": "manage_knowledge",
                "operation": "inspect",
                "document": {
                    "document_id": document["document_id"],
                    "title": document.get("title"),
                    "canonical_url": document["canonical_url"],
                    "source_type": document["source_type"],
                    "created_at": document["created_at"],
                    "updated_at": document["updated_at"],
                },
                "revision": {
                    "revision_id": revision["revision_id"],
                    "source_url": revision["source_url"],
                    "final_url": revision.get("final_url"),
                    "status": revision["status"],
                    "extracted_at": revision["extracted_at"],
                },
                "chunk_count": len(chunks),
            }
        )

    if arguments.domain == "knowledge" and arguments.action == "add_knowledge":
        supabase_client = getattr(request.app.state, "supabase_client", None)
        if supabase_client is None:
            return _tool_error(
                "knowledge_core_unavailable",
                "The knowledge core is not configured.",
                "Use domain=extraction with action=scrape for stateless public extraction, or configure Supabase knowledge storage.",
            )

        try:
            access_context = await _resolve_knowledge_access_context(
                request,
                organization_id=arguments.organization_id,
                collection_id=arguments.collection_id,
                action="ingest",
            )
        except TimeoutError:
            return _timeout_tool_error("authentication")
        except HTTPException as error:
            detail = error.detail if isinstance(error.detail, dict) else {}
            return _tool_error(
                str(detail.get("code", "invalid_session")),
                str(detail.get("message", "A valid sign-in session is required.")),
            )

        try:
            ingested = await ingest_public_knowledge(
                request=request,
                settings=settings,
                url=arguments.url or "",
                access_context=access_context,
                max_tokens=arguments.max_tokens,
                overlap_tokens=0,
            )
        except TimeoutError:
            return _timeout_tool_error("ingestion")
        except HTTPException as error:
            detail = error.detail if isinstance(error.detail, dict) else {}
            return _tool_error(
                str(detail.get("code", "ingestion_failed")),
                str(detail.get("message", "Unable to ingest the requested page.")),
            )

        return _tool_result(
            {
                "domain": "knowledge",
                "action": "add_knowledge",
                "document_id": ingested.document.document_id,
                "revision_id": ingested.revision_id,
                "title": ingested.document.title,
                "source_url": ingested.revision.source_url,
                "chunk_count": len(ingested.chunks),
                "status": "ready",
            }
        )

    if arguments.domain == "extraction":
        scrape_params = dict(params)
        scrape_params["name"] = TOOL_NAME
        scrape_params["arguments"] = {
            "url": arguments.url,
            "mode": "scrape",
            "max_tokens": arguments.max_tokens,
        }
        from bintu.mcp.streamable import _tools_call_result

        return await _tools_call_result(
            request=request,
            settings=settings,
            request_id=request_id,
            params=scrape_params,
        )

    supabase_client = getattr(request.app.state, "supabase_client", None)
    if supabase_client is None:
        return _tool_error(
            "knowledge_core_unavailable",
            "The knowledge core is not configured.",
            "Use domain=extraction with action=scrape for stateless public extraction, or configure Supabase knowledge storage.",
        )

    try:
        access_context = await _resolve_knowledge_access_context(
            request,
            organization_id=arguments.organization_id,
            collection_id=arguments.collection_id,
        )
    except TimeoutError:
        return _timeout_tool_error("authentication")
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, dict) else {}
        return _tool_error(
            str(detail.get("code", "invalid_session")),
            str(detail.get("message", "A valid sign-in session is required.")),
        )

    state = getattr(request, "state", None)
    principal = getattr(state, "bintu_principal", None) or SimpleNamespace(
        user_id=access_context.user_id,
        organization_id=access_context.organization_id,
    )
    try:
        await enforce_entitlement(request, principal, "rag.answer")
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, dict) else {}
        return _tool_error(
            str(detail.get("code", "quota_exceeded")),
            str(detail.get("message", "Plan quota exhausted or subscription missing.")),
            "Upgrade your plan or wait for the next billing period.",
        )

    answer_service = build_rag_answer_service(supabase_client)

    try:
        answer = await answer_service.answer(
            query=arguments.query or "",
            limit=arguments.limit,
            access_context=access_context,
            document_id=arguments.document_id,
            mode=arguments.mode,
        )
    except TimeoutError:
        return _timeout_tool_error("retrieval")

    queue_usage_event(
        request,
        UsageEvent.now(
            identity=access_context.user_id,
            organization_id=access_context.organization_id,
            source="mcp",
            feature="rag.answer",
            quantity=1,
        ),
    )

    return _tool_result(
        {
            "domain": "knowledge",
            "action": "ask_knowledge",
            "document_id": arguments.document_id,
            "answer": answer.answer,
            "insufficient_evidence": answer.insufficient_evidence,
            "abstention_reason": answer.abstention_reason,
            "evidence_score": getattr(answer, "evidence_score", None),
            "evidence_confidence": getattr(answer, "confidence", None),
            "status": (
                "answered"
                if not answer.insufficient_evidence
                else ("partial" if answer.related_passages else "insufficient_evidence")
            ),
            "related_passages": [
                {
                    "chunk_id": citation.chunk_id,
                    "revision_id": citation.revision_id,
                    "document_id": citation.document_id,
                    "source_url": citation.source_url,
                    "final_url": citation.final_url,
                    "heading_path": list(citation.heading_path),
                    "char_start": citation.char_start,
                    "char_end": citation.char_end,
                    "quote": citation.quote,
                    "citation_origin": citation.citation_origin,
                }
                for citation in answer.related_passages
            ],
            "citations": [
                {
                    "chunk_id": citation.chunk_id,
                    "revision_id": citation.revision_id,
                    "document_id": citation.document_id,
                    "source_url": citation.source_url,
                    "final_url": citation.final_url,
                    "heading_path": list(citation.heading_path),
                    "char_start": citation.char_start,
                    "char_end": citation.char_end,
                    "quote": citation.quote,
                    "citation_origin": citation.citation_origin,
                }
                for citation in answer.citations
            ],
        }
    )


_db_logger = logging.getLogger("bintu.mcp.assistant")


# Map database errors from any knowledge operation to typed tool errors.
async def call_assistant_tool(*args: Any, **kwargs: Any) -> dict[str, Any]:
    try:
        return await _call_assistant_tool_impl(*args, **kwargs)
    except APIError as error:
        code = str(getattr(error, "code", "") or "")
        _db_logger.warning(
            "knowledge_database_error code=%s message=%s",
            code,
            getattr(error, "message", ""),
        )
        if code == "22P02":
            return _tool_error(
                "invalid_arguments",
                "An identifier in the request has an invalid format.",
                "Check document_id, organization_id and collection_id.",
            )
        if code == "PGRST116":
            return _tool_error(
                "document_not_found",
                "The requested knowledge document was not found.",
            )
        return _tool_error(
            "knowledge_core_error",
            "The knowledge store could not complete the request.",
            "Retry shortly. If the problem persists, contact support.",
        )
