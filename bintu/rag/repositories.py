"""Repository contracts and an in-memory implementation for RAG ingestion."""

from __future__ import annotations

import hashlib
import uuid
from typing import Protocol

from bintu.access.models import AccessContext
from bintu.extraction.rag_chunking import make_chunk_id
from bintu.rag.models import (
    Document,
    DocumentRevision,
    IngestedRevision,
    RagChunk,
)


class ChunkRepository(Protocol):
    """Persist and retrieve canonical RAG chunks."""

    def ingest_revision(
        self,
        document: Document,
        revision: DocumentRevision,
        chunks: list[RagChunk],
    ) -> IngestedRevision:
        """Ingest one document revision and its chunks."""
        ...


class InMemoryChunkRepository:
    """In-memory repository used for domain contract tests."""

    def __init__(self) -> None:
        self._documents: dict[str, Document] = {}
        self._revisions: dict[tuple[str, str], IngestedRevision] = {}
        self._source_text_by_revision: dict[str, str] = {}

    def ingest_revision(
        self,
        document: Document,
        revision: DocumentRevision,
        chunks: list[RagChunk],
    ) -> IngestedRevision:
        revision_key = (document.document_id, revision.content_sha256)

        existing = self._revisions.get(revision_key)
        if existing is not None:
            return existing

        revision_id = uuid.uuid4().hex
        persisted_revision = DocumentRevision(
            revision_id=revision_id,
            document_id=document.document_id,
            source_url=revision.source_url,
            final_url=revision.final_url,
            content_sha256=revision.content_sha256,
            content_fingerprint=revision.content_fingerprint,
            extracted_at=revision.extracted_at,
            language=revision.language,
            status=revision.status,
            chunk_strategy=revision.chunk_strategy,
            chunk_max_tokens=revision.chunk_max_tokens,
            chunk_overlap_tokens=revision.chunk_overlap_tokens,
            source_text=revision.source_text,
        )

        persisted_chunks = tuple(
            self._persist_chunk(
                document=document,
                revision=persisted_revision,
                chunk=chunk,
            )
            for chunk in chunks
        )

        result = IngestedRevision(
            revision_id=revision_id,
            document=document,
            revision=persisted_revision,
            chunks=persisted_chunks,
        )
        self._source_text_by_revision[revision_id] = revision.source_text or ""
        self._documents[document.document_id] = document
        self._revisions[revision_key] = result
        return result

    def _persist_chunk(
        self,
        *,
        document: Document,
        revision: DocumentRevision,
        chunk: RagChunk,
    ) -> RagChunk:
        chunk_sha256 = hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
        chunk_id = chunk.chunk_id or make_chunk_id(
            source_url=revision.source_url,
            content_sha256=revision.content_sha256,
            chunk_strategy=chunk.chunk_strategy,
            chunk_index=chunk.chunk_index,
        )

        return RagChunk(
            chunk_id=chunk_id,
            revision_id=revision.revision_id,
            document_id=document.document_id,
            owner_identity=document.owner_identity,
            chunk_index=chunk.chunk_index,
            chunk_strategy=chunk.chunk_strategy,
            text=chunk.text,
            chunk_sha256=chunk_sha256,
            heading_path=chunk.heading_path,
            section_path=chunk.section_path,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
            source_url=revision.source_url,
            final_url=revision.final_url,
            content_sha256=revision.content_sha256,
            content_fingerprint=revision.content_fingerprint,
            extracted_at=revision.extracted_at,
            access_labels=chunk.access_labels,
            quote=chunk.quote,
            citation_origin=chunk.citation_origin,
        )


    async def get_revision_source_text(
        self,
        *,
        access_context: AccessContext,
        revision_id: str,
    ) -> str | None:
        for (_document_id, _content_sha256), ingested in self._revisions.items():
            if ingested.revision_id != revision_id:
                continue
            document = ingested.document
            if access_context.role == "service":
                source_text = self._source_text_by_revision.get(revision_id)
                return source_text if source_text is not None else None
            if (
                document.visibility == "personal"
                and document.owner_user_id == access_context.user_id
            ):
                source_text = self._source_text_by_revision.get(revision_id)
                return source_text if source_text is not None else None
            if (
                document.visibility == "organization"
                and document.organization_id == access_context.organization_id
                and (
                    document.collection_id is None
                    or document.collection_id in access_context.permitted_collection_ids
                )
            ):
                source_text = self._source_text_by_revision.get(revision_id)
                return source_text if source_text is not None else None
            if document.visibility == "public":
                source_text = self._source_text_by_revision.get(revision_id)
                return source_text if source_text is not None else None
            return None
        return None


class RevisionSourceRepository(Protocol):
    """Retrieves revision source text for citation verification."""

    async def get_revision_source_text(
        self,
        *,
        access_context: AccessContext,
        revision_id: str,
    ) -> str | None:
        ...
