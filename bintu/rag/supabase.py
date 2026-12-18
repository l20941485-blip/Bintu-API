"""Supabase-backed persistence adapter for the RAG knowledge core."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from bintu.access.models import AccessContext
from bintu.extraction.rag_chunking import make_chunk_id
from bintu.integrations.supabase import execute_supabase_rpc
from bintu.rag.models import (
    Document,
    DocumentRevision,
    IngestedRevision,
    RagChunk,
)


class SupabaseChunkRepository:
    """Persist RAG revisions and chunks through a transactional Supabase RPC."""

    def __init__(self, supabase_client: Any) -> None:
        self._supabase_client = supabase_client

    async def ingest_revision(
        self,
        document: Document,
        revision: DocumentRevision,
        chunks: list[RagChunk],
    ) -> IngestedRevision:
        if (
            document.owner_user_id is None
            and document.owner_identity is None
            and document.visibility == "personal"
        ):
            response = await execute_supabase_rpc(
                self._supabase_client,
                "ingest_rag_revision",
                {
                    "p_document": {
                        "canonical_url": document.canonical_url,
                        "title": document.title,
                        "source_type": document.source_type,
                        "owner_identity": document.owner_identity,
                    },
                    "p_revision": {
                        "source_url": revision.source_url,
                        "final_url": revision.final_url,
                        "content_sha256": revision.content_sha256,
                        "content_fingerprint": revision.content_fingerprint,
                        "extracted_at": revision.extracted_at,
                        "language": revision.language,
                        "status": revision.status,
                        "chunk_strategy": revision.chunk_strategy,
                        "chunk_max_tokens": revision.chunk_max_tokens,
                        "chunk_overlap_tokens": revision.chunk_overlap_tokens,
                        "source_text": revision.source_text,
                    },
                    "p_chunks": [self._chunk_payload(chunk) for chunk in chunks],
                },
            )
        else:
            response = await execute_supabase_rpc(
                self._supabase_client,
                "ingest_bintu_rag_revision",
                {
                    "p_document": {
                        "canonical_url": document.canonical_url,
                        "title": document.title,
                        "source_type": document.source_type,
                        "owner_user_id": document.owner_user_id,
                        "organization_id": document.organization_id,
                        "collection_id": document.collection_id,
                        "visibility": document.visibility,
                    },
                    "p_revision": {
                        "source_url": revision.source_url,
                        "final_url": revision.final_url,
                        "content_sha256": revision.content_sha256,
                        "content_fingerprint": revision.content_fingerprint,
                        "extracted_at": revision.extracted_at,
                        "language": revision.language,
                        "status": revision.status,
                        "chunk_strategy": revision.chunk_strategy,
                        "chunk_max_tokens": revision.chunk_max_tokens,
                        "chunk_overlap_tokens": revision.chunk_overlap_tokens,
                        "source_text": revision.source_text,
                    },
                    "p_chunks": [self._chunk_payload(chunk) for chunk in chunks],
                },
            )

        data = response.data
        if not isinstance(data, dict) or not data.get("document_id") or not data.get("revision_id"):
            raise ValueError("Invalid RPC response from ingest_rag_revision: missing document_id or revision_id")
        document_id = data["document_id"]
        revision_id = data["revision_id"]
        if document.source_metadata:
            await _store_source_metadata(
                self._supabase_client, document_id, document.source_metadata
            )
        raw_chunk_results = data.get("chunks")
        chunk_results = raw_chunk_results if isinstance(raw_chunk_results, list) else []

        persisted_document = Document(
            document_id=document_id,
            canonical_url=document.canonical_url,
            title=document.title,
            source_type=document.source_type,
            owner_user_id=document.owner_user_id,
            organization_id=document.organization_id,
            collection_id=document.collection_id,
            visibility=document.visibility,
        )

        persisted_revision = DocumentRevision(
            revision_id=revision_id,
            document_id=document_id,
            source_url=revision.source_url,
            final_url=revision.final_url,
            source_text=revision.source_text,
            content_sha256=revision.content_sha256,
            content_fingerprint=revision.content_fingerprint,
            extracted_at=revision.extracted_at,
            language=revision.language,
            status=revision.status,
            chunk_strategy=revision.chunk_strategy,
            chunk_max_tokens=revision.chunk_max_tokens,
            chunk_overlap_tokens=revision.chunk_overlap_tokens,
        )

        persisted_chunks = tuple(
            self._persist_chunk(
                document=persisted_document,
                revision=persisted_revision,
                chunk=chunk,
                result=chunk_results[index] if index < len(chunk_results) and isinstance(chunk_results[index], dict) else {},
            )
            for index, chunk in enumerate(chunks)
        )

        return IngestedRevision(
            revision_id=revision_id,
            document=persisted_document,
            revision=persisted_revision,
            chunks=persisted_chunks,
        )

    def _chunk_payload(self, chunk: RagChunk) -> dict[str, Any]:
        chunk_sha256 = hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
        chunk_id = make_chunk_id(
            source_url=chunk.source_url,
            content_sha256=chunk.content_sha256,
            chunk_strategy=chunk.chunk_strategy,
            chunk_index=chunk.chunk_index,
        )

        return {
            "chunk_id": chunk_id,
            "chunk_index": chunk.chunk_index,
            "chunk_strategy": chunk.chunk_strategy,
            "text": chunk.text,
            "chunk_sha256": chunk_sha256,
            "heading_path": list(chunk.heading_path),
            "section_path": chunk.section_path,
            "char_start": chunk.char_start,
            "char_end": chunk.char_end,
            "source_url": chunk.source_url,
            "final_url": chunk.final_url,
            "content_sha256": chunk.content_sha256,
            "content_fingerprint": chunk.content_fingerprint,
            "extracted_at": chunk.extracted_at,
            "access_labels": list(chunk.access_labels),
            "quote": chunk.quote,
            "citation_origin": chunk.citation_origin,
        }

    def _persist_chunk(
        self,
        *,
        document: Document,
        revision: DocumentRevision,
        chunk: RagChunk,
        result: dict[str, Any],
    ) -> RagChunk:
        fallback_chunk_id = chunk.chunk_id or make_chunk_id(
            source_url=chunk.source_url,
            content_sha256=chunk.content_sha256,
            chunk_strategy=chunk.chunk_strategy,
            chunk_index=chunk.chunk_index,
        )
        fallback_sha256 = chunk.chunk_sha256 or hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
        return RagChunk(
            chunk_id=str(result.get("chunk_id") or fallback_chunk_id),
            revision_id=revision.revision_id,
            document_id=document.document_id,
            owner_identity=document.owner_identity,
            chunk_index=chunk.chunk_index,
            chunk_strategy=chunk.chunk_strategy,
            text=chunk.text,
            chunk_sha256=str(result.get("chunk_sha256") or fallback_sha256),
            heading_path=chunk.heading_path,
            section_path=chunk.section_path,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
            source_url=chunk.source_url,
            final_url=chunk.final_url,
            content_sha256=chunk.content_sha256,
            content_fingerprint=chunk.content_fingerprint,
            extracted_at=chunk.extracted_at,
            access_labels=chunk.access_labels,
            quote=str(result.get("quote") or chunk.quote),
            citation_origin=str(
                result.get("citation_origin") or chunk.citation_origin
            ),
        )


@dataclass(frozen=True)
class DocumentSummary:
    """A user-owned document summary for knowledge management."""

    document_id: str
    canonical_url: str
    title: str | None
    source_type: str
    created_at: str
    updated_at: str
    revision_count: int
    chunk_count: int | None = None
    source_metadata: dict | None = None


class SupabaseDocumentRepository:
    """Lists user-owned RAG documents through a Supabase RPC."""

    def __init__(self, supabase_client: Any) -> None:
        self._supabase_client = supabase_client

    async def list_documents(
        self,
        *,
        access_context: AccessContext | None = None,
        owner_identity: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[DocumentSummary], int]:
        if access_context is None:
            access_context = AccessContext(
                user_id=owner_identity or "",
                organization_id=None,
                role="personal" if owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=(),
            )
        if limit < 1:
            raise ValueError("limit must be at least 1")
        if offset < 0:
            raise ValueError("offset must be >= 0")

        response = await execute_supabase_rpc(
            self._supabase_client,
            "list_rag_documents" if owner_identity is not None else "list_bintu_documents",
            {
                **({"p_owner_identity": owner_identity} if owner_identity is not None else {
                    "p_user_id": access_context.user_id,
                    "p_organization_id": access_context.organization_id,
                    "p_collection_ids": list(access_context.permitted_collection_ids),
                }),
                "p_limit": limit,
                "p_offset": offset,
            },
        )

        rows = response.data or []
        metadata_by_id = await _load_source_metadata(
            self._supabase_client, [row["document_id"] for row in rows]
        )

        documents = [
            DocumentSummary(
                document_id=row["document_id"],
                canonical_url=row["canonical_url"],
                title=row.get("title"),
                source_type=row["source_type"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                revision_count=int(row["revision_count"]),
                source_metadata=metadata_by_id.get(row["document_id"]),
                chunk_count=(
                    int(row["chunk_count"]) if row.get("chunk_count") is not None else None
                ),
            )
            for row in rows
        ]

        total = int(rows[0].get("total", len(rows))) if rows else 0

        return documents, total


class SupabaseDocumentDeletionRepository:
    """Deletes user-owned RAG documents through a Supabase RPC."""

    def __init__(self, supabase_client: Any) -> None:
        self._supabase_client = supabase_client

    async def delete_document(
        self,
        *,
        access_context: AccessContext | None = None,
        owner_identity: str | None = None,
        document_id: str,
    ) -> bool:
        if access_context is None:
            access_context = AccessContext(
                user_id=owner_identity or "",
                organization_id=None,
                role="personal" if owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=(),
            )
        response = await execute_supabase_rpc(
            self._supabase_client,
            "delete_rag_document" if owner_identity is not None else "delete_bintu_document",
            {
                **({"p_owner_identity": owner_identity} if owner_identity is not None else {
                    "p_user_id": access_context.user_id,
                    "p_organization_id": access_context.organization_id,
                    "p_collection_ids": list(access_context.permitted_collection_ids),
                }),
                "p_document_id": document_id,
            },
        )

        payload = response.data
        if isinstance(payload, dict) and "deleted" in payload:
            return bool(payload["deleted"])
        return bool(payload)


class SupabaseDocumentDetailRepository:
    """Fetches detailed metadata for a user-owned RAG document."""

    def __init__(self, supabase_client: Any) -> None:
        self._supabase_client = supabase_client

    async def get_document_details(
        self,
        *,
        access_context: AccessContext | None = None,
        owner_identity: str | None = None,
        document_id: str,
    ) -> dict[str, Any] | None:
        if access_context is None:
            access_context = AccessContext(
                user_id=owner_identity or "",
                organization_id=None,
                role="personal" if owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=(),
            )
        response = await execute_supabase_rpc(
            self._supabase_client,
            "get_rag_document_details" if owner_identity is not None else "get_bintu_document_details",
            {
                **({"p_owner_identity": owner_identity} if owner_identity is not None else {
                    "p_user_id": access_context.user_id,
                    "p_organization_id": access_context.organization_id,
                    "p_collection_ids": list(access_context.permitted_collection_ids),
                }),
                "p_document_id": document_id,
            },
        )

        return response.data


class SupabaseRevisionSourceRepository:
    """Fetches revision source text through an authorized Supabase RPC."""

    def __init__(self, supabase_client: Any) -> None:
        self._supabase_client = supabase_client

    async def get_revision_source_text(
        self,
        *,
        access_context: AccessContext,
        revision_id: str,
    ) -> str | None:
        if not access_context.user_id:
            raise PermissionError("authenticated owner required")

        response = await execute_supabase_rpc(
            self._supabase_client,
            "get_authorized_revision_source_text",
            {
                "p_user_id": access_context.user_id,
                "p_organization_id": access_context.organization_id,
                "p_permitted_collection_ids": list(
                    access_context.permitted_collection_ids
                ),
                "p_permitted_access_labels": list(
                    access_context.permitted_access_labels
                ),
                "p_revision_id": revision_id,
            },
        )

        source_text = response.data
        return source_text if isinstance(source_text, str) else None


async def _store_source_metadata(client: Any, document_id: str, metadata: dict) -> None:
    """Persist bibliographic metadata. A failure must never fail the ingest."""
    try:
        await (
            client.table("documents")
            .update({"source_metadata": metadata})
            .eq("document_id", document_id)
            .execute()
        )
    except Exception:
        import logging

        logging.getLogger("bintu.rag").warning("source_metadata_store_failed", exc_info=True)


async def _load_source_metadata(client: Any, document_ids: list[str]) -> dict[str, dict]:
    """Load metadata for documents the caller was already authorized to list."""
    if not document_ids:
        return {}
    try:
        response = await (
            client.table("documents")
            .select("document_id,source_metadata")
            .in_("document_id", document_ids)
            .execute()
        )
    except Exception:
        import logging

        logging.getLogger("bintu.rag").warning("source_metadata_load_failed", exc_info=True)
        return {}
    return {
        row["document_id"]: row["source_metadata"]
        for row in (response.data or [])
        if row.get("source_metadata")
    }
