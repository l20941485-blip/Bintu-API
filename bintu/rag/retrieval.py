"""Keyword retrieval over the RAG knowledge core."""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Protocol

from bintu.access.models import AccessContext


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieval result with enough provenance to support citations."""

    chunk_id: str
    revision_id: str
    document_id: str
    text: str
    score: float
    source_url: str
    final_url: str | None
    heading_path: tuple[str, ...]
    access_labels: tuple[str, ...]
    char_start: int | None = None
    char_end: int | None = None
    quote: str = ""
    citation_origin: str = "chunk_evidence"


class RetrievalRepository(Protocol):
    """Retrieves authorization-filtered RAG chunks."""

    async def search_chunks(
        self,
        *,
        query: str,
        limit: int,
        access_context: AccessContext,
        document_id: str | None = None,
    ) -> list[RetrievedChunk]:
        ...


class RagRetrievalService:
    """Provides a keyword retrieval baseline for RAG queries."""

    def __init__(self, repository: RetrievalRepository) -> None:
        self._repository = repository

    async def search(
        self,
        *,
        query: str,
        limit: int = 8,
        access_context: AccessContext | None = None,
        document_id: str | None = None,
        access_labels: tuple[str, ...] | list[str] | None = None,
        owner_identity: str | None = None,
    ) -> list[RetrievedChunk]:
        if access_context is None:
            access_context = AccessContext(
                user_id=owner_identity or "",
                organization_id=None,
                role="personal" if owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=tuple(access_labels or ()),
            )
        if not query or not query.strip():
            raise ValueError("query must not be blank")

        if limit <= 0:
            raise ValueError("limit must be positive")

        search_method = self._repository.search_chunks
        parameters = inspect.signature(search_method).parameters
        kwargs = {
            "query": query.strip(),
            "limit": limit,
            "document_id": document_id,
        }
        if "access_context" in parameters:
            kwargs["access_context"] = access_context
        if "owner_identity" in parameters:
            kwargs["owner_identity"] = access_context.user_id or None
        if "access_labels" in parameters:
            kwargs["access_labels"] = access_context.permitted_access_labels
        elif any(
            parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in parameters.values()
        ):
            kwargs["owner_identity"] = access_context.user_id or None
            kwargs["access_labels"] = access_context.permitted_access_labels
        rows = await search_method(**kwargs)
        return self._deduplicate_chunks(rows, limit=limit)

    def _deduplicate_chunks(
        self,
        chunks: list[RetrievedChunk],
        *,
        limit: int,
    ) -> list[RetrievedChunk]:
        deduped: list[RetrievedChunk] = []
        seen_ids: set[str] = set()
        seen_texts: set[str] = set()

        for chunk in chunks:
            normalized_text = " ".join(chunk.text.split()).casefold()
            if chunk.chunk_id in seen_ids or normalized_text in seen_texts:
                continue
            seen_ids.add(chunk.chunk_id)
            seen_texts.add(normalized_text)
            deduped.append(chunk)
            if len(deduped) >= limit:
                break

        return deduped
