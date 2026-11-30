from __future__ import annotations

import asyncio
from dataclasses import dataclass

from bintu_api.extraction.rag_chunking import SemanticChunk
from bintu_api.rag.ingestion import (
    ExtractionIngestionRequest,
    RagIngestionService,
)
from bintu_api.rag.models import (
    Document,
    DocumentRevision,
    IngestedRevision,
    RagChunk,
)


@dataclass
class FakeRepository:
    async def ingest_revision(
        self,
        document: Document,
        revision: DocumentRevision,
        chunks: list[RagChunk],
    ) -> IngestedRevision:
        self.chunks = chunks
        return IngestedRevision(
            revision_id="revision-1",
            document=document,
            revision=revision,
            chunks=tuple(chunks),
        )


def _request(
    source_text: str,
    chunks: list[SemanticChunk],
) -> ExtractionIngestionRequest:
    return ExtractionIngestionRequest(
        canonical_url="https://example.test/article",
        title="Example",
        source_type="web",
        owner_identity="user-1",
        source_url="https://example.test/article",
        final_url="https://example.test/article",
        content_sha256="content-hash",
        content_fingerprint=None,
        extracted_at="2026-11-30T00:00:00Z",
        language=None,
        status="active",
        chunks=chunks,
        source_text=source_text,
        access_labels=("public",),
    )


def _chunk(
    *,
    text: str,
    char_start: int,
    char_end: int,
) -> SemanticChunk:
    return SemanticChunk(
        chunk_id="chunk-1",
        index=0,
        text=text,
        heading_path=("Alpha heading",),
        char_start=char_start,
        char_end=char_end,
        source_url="https://example.test/article",
        final_url="https://example.test/article",
        content_sha256="content-hash",
        extracted_at="2026-11-30T00:00:00Z",
        approx_tokens=10,
        tokens=10,
        chunk_strategy="semantic",
    )


def test_exact_source_span_is_validated() -> None:
    source_text = "Alpha heading\n\nThe supported claim is exact."
    chunk = _chunk(
        text="The supported claim is exact.",
        char_start=15,
        char_end=44,
    )
    repository = FakeRepository()
    service = RagIngestionService(repository)

    result = asyncio.run(service.ingest(_request(source_text, [chunk])))

    assert result.chunks[0].citation_origin == "exact_source_span"
    assert result.chunks[0].quote == "The supported claim is exact."
    assert result.chunks[0].char_start == 15
    assert result.chunks[0].char_end == 44


def test_unmatched_offsets_remain_chunk_evidence() -> None:
    source_text = "Alpha heading\n\nDifferent source text."
    chunk = _chunk(
        text="The supported claim is exact.",
        char_start=15,
        char_end=44,
    )
    repository = FakeRepository()
    service = RagIngestionService(repository)

    result = asyncio.run(service.ingest(_request(source_text, [chunk])))

    assert result.chunks[0].citation_origin == "chunk_evidence"
    assert result.chunks[0].quote == "The supported claim is exact."
