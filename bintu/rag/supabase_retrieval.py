"""Supabase-backed keyword retrieval for the RAG knowledge core."""

from __future__ import annotations

import logging
import os
from typing import Any

from bintu.access.models import AccessContext
from bintu.integrations.supabase import execute_supabase_rpc
from bintu.rag.embedding import Embedder
from bintu.rag.embedding_edge import EdgeFunctionEmbedder
from bintu.rag.retrieval import RetrievedChunk

logger = logging.getLogger(__name__)


def _default_embedder() -> Embedder | None:
    """Return a hybrid-retrieval embedder only when explicitly enabled.

    BINTU_EMBEDDING_PROVIDER=local|edge overrides; otherwise a configured
    BINTU_DATABASE_URL (standalone) selects local embeddings.
    """
    flag = os.getenv("RAG_HYBRID_RETRIEVAL_ENABLED", "").strip().lower()
    if flag not in {"1", "true", "yes", "on"}:
        return None
    provider = os.getenv("BINTU_EMBEDDING_PROVIDER", "").strip().lower()
    if not provider:
        provider = "local" if os.getenv("BINTU_DATABASE_URL", "").strip() else "edge"
    if provider == "local":
        from bintu.rag.embedding import FastEmbedEmbedder

        return FastEmbedEmbedder()
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not key:
        return None
    region = os.getenv("EMBEDDING_FUNCTION_REGION", "").strip() or None
    return EdgeFunctionEmbedder(url, key, region=region)


class SupabaseRetrievalRepository:
    """Retrieves RAG chunks through a Supabase RPC."""

    def __init__(self, supabase_client: Any, embedder: Embedder | None = None) -> None:
        self._supabase_client = supabase_client
        self._embedder = embedder if embedder is not None else _default_embedder()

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
        if not access_context.user_id:
            raise PermissionError("authenticated owner required")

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
        if self._embedder is not None:
            try:
                query_embedding = await self._embedder.embed_query(query)
                hybrid = await execute_supabase_rpc(
                    self._supabase_client,
                    "search_authorized_rag_chunks_hybrid",
                    {
                        **params,
                        "p_query_embedding": query_embedding,
                        "p_embedding_model": self._embedder.model_name,
                    },
                )
                return [self._to_retrieved_chunk(row) for row in hybrid.data or []]
            except Exception:
                logger.warning("hybrid_retrieval_failed_falling_back_to_keyword", exc_info=True)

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
