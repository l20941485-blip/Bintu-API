"""Refresh workflow for a user-owned RAG knowledge document."""

from __future__ import annotations

import asyncio
import inspect

from fastapi import HTTPException, Request

from bintu.access.models import AccessContext
from bintu.api import scrape_adapter as routes_common
from bintu.rag.ingestion_workflow import (
    DEFAULT_INGEST_MAX_TOKENS,
    DEFAULT_INGEST_OVERLAP_TOKENS,
    ingest_url_to_knowledge_core,
)
from bintu.rag.models import IngestedRevision
from bintu.rag.supabase import SupabaseDocumentDetailRepository
from bintu.settings import Settings

DEFAULT_REFRESH_MAX_TOKENS = DEFAULT_INGEST_MAX_TOKENS
DEFAULT_REFRESH_OVERLAP_TOKENS = DEFAULT_INGEST_OVERLAP_TOKENS


async def refresh_user_knowledge(
    request: Request,
    settings: Settings,
    document_id: str,
    access_context: AccessContext | None = None,
    user_id: str | None = None,
    *,
    skip_cache: bool = False,
) -> IngestedRevision:
    """Refresh one user-owned document using its stored canonical URL."""
    if isinstance(access_context, str) and user_id is None:
        user_id = document_id
        document_id = access_context
        access_context = None
    if access_context is None:
        access_context = AccessContext(
            user_id=user_id or "",
            organization_id=None,
            role="personal" if user_id else "public",
            permitted_collection_ids=(),
            permitted_access_labels=(),
        )
    supabase_client = getattr(request.app.state, "supabase_client", None)
    if supabase_client is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "knowledge_core_unavailable",
                "message": "The knowledge core is not configured.",
                "hint": "Verify Supabase and knowledge store configuration before retrying.",
            },
        )

    detail_repository = SupabaseDocumentDetailRepository(supabase_client)
    detail_method = detail_repository.get_document_details
    parameters = inspect.signature(detail_method).parameters
    if "access_context" in parameters:
        details = await detail_method(
            access_context=access_context,
            document_id=document_id,
        )
    else:
        details = await detail_method(
            owner_identity=access_context.user_id,
            document_id=document_id,
        )

    if not details:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "document_not_found",
                "message": "The requested knowledge document was not found.",
                "hint": "Verify the document_id or list stored documents first.",
            },
        )

    canonical_url = (details["document"].get("canonical_url") or "").strip()
    if canonical_url.startswith("upload://"):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "refresh_not_supported",
                "message": "Uploaded documents cannot be refreshed from a URL.",
                "hint": "Upload the updated file to create a new revision.",
            },
        )
    if not canonical_url:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_document_source",
                "message": "The stored knowledge document is missing a valid canonical URL.",
                "hint": "Re-ingest the document from a valid source URL.",
            },
        )

    raw_access_labels = details.get("access_labels") or ()
    access_labels = tuple(
        label
        for label in raw_access_labels
        if isinstance(label, str) and label.strip()
    )
    if access_context is not None:
        access_context = AccessContext(
            user_id=access_context.user_id,
            organization_id=access_context.organization_id,
            role=access_context.role,
            permitted_collection_ids=access_context.permitted_collection_ids,
            permitted_access_labels=access_labels,
        )

    chunking = details.get("chunking") or {}
    stored_max_tokens = chunking.get("max_tokens")
    stored_overlap_tokens = chunking.get("overlap_tokens")

    if isinstance(stored_max_tokens, int) and stored_max_tokens >= 1:
        max_tokens = stored_max_tokens
    else:
        max_tokens = DEFAULT_REFRESH_MAX_TOKENS

    if (
        isinstance(stored_overlap_tokens, int)
        and stored_overlap_tokens >= 0
        and stored_overlap_tokens < max_tokens
    ):
        overlap_tokens = stored_overlap_tokens
    else:
        overlap_tokens = DEFAULT_REFRESH_OVERLAP_TOKENS

    rate_limiter = getattr(request.app.state, "rate_limiter", None)
    if rate_limiter is not None:
        identity = routes_common.rate_limit_identity(request, settings)
        await asyncio.to_thread(
            rate_limiter.check,
            identity,
        )

    return await ingest_url_to_knowledge_core(
        request,
        settings,
        canonical_url,
        access_context=access_context,
        owner_identity=access_context.user_id or None,
        access_labels=access_context.permitted_access_labels,
        max_tokens=max_tokens,
        overlap_tokens=overlap_tokens,
        skip_cache=skip_cache,
    )
