"""Supabase-backed keyword retrieval for the RAG knowledge core."""

from __future__ import annotations

from typing import Any

from bintu.access.models import AccessContext
from bintu.integrations.supabase import execute_supabase_rpc
from bintu.rag.retrieval import RetrievedChunk


class SupabaseRetrievalRepository:
    """Retrieves RAG chunks through a Supabase RPC."""

    def __init__(self, supabase_client: Any) -> None:
        self._supabase_client = supabase_client

    async def search_chunks(
        self,
        *,
        query: str,
        limit: int,
        access_context: AccessContext | None = None,
        access_labels: tuple[str, ...] | list[str] | None = None,
        owner_identity: str | None = None,
        document_id: str | None = None,
    ) -> list[RetrievedChunk]:
        if access_context is None:
            access_context = AccessContext(
                user_id=owner_identity or "",
                organization_id=None,
                role="personal" if owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=tuple(access_labels or ()),
            )
        if owner_identity is not None or access_labels is not None:
            rpc_name = "search_rag_chunks"
            params = {
                "p_query": query,
                "p_limit": limit,
                "p_access_labels": list(access_context.permitted_access_labels),
                "p_owner_identity": owner_identity,
                "p_document_id": document_id,
            }
        else:
            rpc_name = "search_authorized_rag_chunks"
            params = {
                "p_query": query,
                "p_limit": limit,
                "p_access_labels": list(access_context.permitted_access_labels),
                "p_user_id": access_context.user_id,
                "p_permitted_collection_ids": list(
                    access_context.permitted_collection_ids
                ),
                "p_organization_id": access_context.organization_id,
                "p_document_id": document_id,
            }
        response = await execute_supabase_rpc(
            self._supabase_client,
            rpc_name,
            params,
        )

        return [self._to_retrieved_chunk(row) for row in response.data or []]

    def _to_retrieved_chunk(self, row: dict[str, Any]) -> RetrievedChunk:
        return RetrievedChunk(
            chunk_id=row["chunk_id"],
            revision_id=row["revision_id"],
            document_id=row["document_id"],
            text=row["text"],
            score=float(row["score"]),
            source_url=row["source_url"],
            final_url=row.get("final_url"),
            heading_path=tuple(row.get("heading_path") or ()),
            access_labels=tuple(row.get("access_labels") or ()),
            char_start=row.get("char_start"),
            char_end=row.get("char_end"),
            quote=str(row.get("quote") or ""),
            citation_origin=str(row.get("citation_origin") or "chunk_evidence"),
        )
