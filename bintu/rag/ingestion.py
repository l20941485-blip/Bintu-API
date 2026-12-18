"""Maps extraction output into the RAG knowledge-core persistence contract."""

from __future__ import annotations

import hashlib
import inspect
from collections.abc import Sequence
from dataclasses import dataclass

from bintu.access.models import AccessContext
from bintu.extraction.rag_chunking import SemanticChunk
from bintu.rag.models import (
    Document,
    DocumentRevision,
    IngestedRevision,
    RagChunk,
)
from bintu.rag.repositories import ChunkRepository


@dataclass(frozen=True)
class ExtractionIngestionRequest:
    """Canonical extraction data required to ingest one RAG revision."""

    canonical_url: str
    title: str | None
    source_type: str
    source_url: str
    final_url: str | None
    content_sha256: str
    content_fingerprint: str | None
    extracted_at: str
    language: str | None
    status: str
    chunks: Sequence[SemanticChunk]
    source_text: str
    access_labels: tuple[str, ...] = ()
    chunk_strategy: str = "semantic"
    chunk_max_tokens: int | None = None
    chunk_overlap_tokens: int | None = None
    owner_identity: str | None = None
    access_context: AccessContext | None = None
    collection_id: str | None = None
    source_metadata: dict | None = None


class RagIngestionService:
    """Converts semantic extraction chunks into repository-ready RAG chunks."""

    def __init__(self, repository: ChunkRepository) -> None:
        self._repository = repository

    async def ingest(
        self,
        request: ExtractionIngestionRequest,
    ) -> IngestedRevision:
        access_context = request.access_context
        if access_context is None:
            access_context = AccessContext(
                user_id=request.owner_identity or "",
                organization_id=None,
                role="personal" if request.owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=request.access_labels,
            )
        document = Document(
            document_id=self._document_id(request),
            canonical_url=request.canonical_url,
            title=request.title,
            source_type=request.source_type,
            owner_user_id=None if access_context.role == "service" else access_context.user_id,
            owner_identity=(
                None
                if access_context.role == "service"
                else (access_context.user_id or None)
            ),
            organization_id=access_context.organization_id,
            collection_id=request.collection_id,
            source_metadata=request.source_metadata,
            visibility=(
                "public"
                if access_context.role == "service"
                else (
                    "organization"
                    if access_context.organization_id is not None
                    else "personal"
                )
            ),
        )

        revision = DocumentRevision(
            revision_id=None,
            document_id=document.document_id,
            source_url=request.source_url,
            final_url=request.final_url,
            content_sha256=request.content_sha256,
            content_fingerprint=request.content_fingerprint,
            extracted_at=request.extracted_at,
            language=request.language,
            status=request.status,
            chunk_strategy=request.chunk_strategy,
            chunk_max_tokens=request.chunk_max_tokens,
            chunk_overlap_tokens=request.chunk_overlap_tokens,
            source_text=request.source_text,
        )

        chunks = [self._to_rag_chunk(request, chunk) for chunk in request.chunks]
        result = self._repository.ingest_revision(document, revision, chunks)
        if inspect.isawaitable(result):
            result = await result
        return result

    def _document_id(self, request: ExtractionIngestionRequest) -> str:
        access_context = request.access_context
        if access_context is None:
            access_context = AccessContext(
                user_id=request.owner_identity or "",
                organization_id=None,
                role="personal" if request.owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=request.access_labels,
            )
        material = "\n".join(
            [
                request.canonical_url,
                request.source_type,
                access_context.user_id,
                access_context.organization_id or "",
                request.collection_id or "",
            ]
        )
        digest = hashlib.sha256(material.encode("utf-8")).hexdigest()
        return f"sha256:{digest}"

    def _to_rag_chunk(
        self,
        request: ExtractionIngestionRequest,
        chunk: SemanticChunk,
    ) -> RagChunk:
        heading_path = tuple(chunk.heading_path)
        section_path = " > ".join(heading_path) if heading_path else None
        citation_origin = "chunk_evidence"
        quote = chunk.text

        if (
            isinstance(chunk.char_start, int)
            and isinstance(chunk.char_end, int)
            and 0 <= chunk.char_start < chunk.char_end <= len(request.source_text)
            and request.source_text[chunk.char_start : chunk.char_end] == chunk.text
        ):
            citation_origin = "exact_source_span"
            quote = request.source_text[chunk.char_start : chunk.char_end]

        return RagChunk(
            chunk_id=chunk.chunk_id,
            revision_id=None,
            document_id=None,
            chunk_index=chunk.index,
            chunk_strategy=chunk.chunk_strategy,
            text=chunk.text,
            chunk_sha256=hashlib.sha256(chunk.text.encode("utf-8")).hexdigest(),
            heading_path=heading_path,
            section_path=section_path,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
            source_url=chunk.source_url or request.source_url,
            final_url=chunk.final_url or request.final_url,
            content_sha256=chunk.content_sha256 or request.content_sha256,
            content_fingerprint=request.content_fingerprint,
            extracted_at=chunk.extracted_at or request.extracted_at,
            access_labels=request.access_labels,
            quote=quote,
            citation_origin=citation_origin,
        )
