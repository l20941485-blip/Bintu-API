"""Ingest an uploaded document into the knowledge core."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Request

from bintu.access.models import AccessContext
from bintu.documents.errors import DocumentRejected
from bintu.documents.limits import DEFAULT_LIMITS, UploadLimits
from bintu.documents.parsers import ParsedDocument, parse_document
from bintu.documents.sniff import safe_filename
from bintu.extraction.rag_chunking import split_semantic_chunks
from bintu.metering.enforcement import enforce_storage
from bintu.rag.ingestion import ExtractionIngestionRequest
from bintu.rag.ingestion_workflow import _embed_ingested_chunks
from bintu.rag.models import IngestedRevision

PARSE_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class UploadIngestResult:
    ingested: IngestedRevision
    parsed: ParsedDocument
    filename: str


def _http(error: DocumentRejected) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=error.as_detail())


async def ingest_upload_to_knowledge_core(
    request: Request,
    *,
    filename: str,
    data: bytes,
    access_context: AccessContext,
    identity: str,
    collection_id: str | None = None,
    title: str | None = None,
    max_tokens: int = 1000,
    overlap_tokens: int = 0,
    limits: UploadLimits = DEFAULT_LIMITS,
    chunk_repository_cls: Any,
    ingestion_service_cls: Any,
    chunk_fn: Any = split_semantic_chunks,
    parse_timeout: float = PARSE_TIMEOUT_SECONDS,
) -> UploadIngestResult:
    client = getattr(request.app.state, "supabase_client", None)
    if client is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "knowledge_core_unavailable",
                "message": "The knowledge core is not configured.",
                "hint": "Verify Supabase and knowledge store configuration before retrying.",
            },
        )

    await asyncio.to_thread(request.app.state.rate_limiter.check, identity)

    if max_tokens < 1 or overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_chunk_settings",
                "message": "overlap_tokens must be >= 0 and less than max_tokens.",
            },
        )

    name = safe_filename(filename)
    if not name:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_filename", "message": "A file name is required."},
        )

    try:
        parsed = await asyncio.wait_for(
            asyncio.to_thread(parse_document, name, data, limits),
            timeout=parse_timeout,
        )
    except DocumentRejected as error:
        raise _http(error) from error
    except TimeoutError as error:
        raise HTTPException(
            status_code=504,
            detail={
                "code": "document_processing_timeout",
                "message": "The document took too long to process.",
            },
        ) from error

    canonical_url = f"upload://{name}"
    extracted_at = datetime.now(UTC).isoformat()
    chunks = chunk_fn(
        parsed.markdown,
        max_tokens=max_tokens,
        overlap_tokens=overlap_tokens,
        source_url=canonical_url,
        final_url=None,
        content_sha256=parsed.sha256,
        extracted_at=extracted_at,
    )
    if not chunks:
        raise _http(
            DocumentRejected(
                "no_ingestable_content", "The document contains no readable text."
            )
        )

    await enforce_storage(request, access_context, parsed.markdown)
    ingestion = ingestion_service_cls(chunk_repository_cls(client))
    ingested = await ingestion.ingest(
        ExtractionIngestionRequest(
            canonical_url=canonical_url,
            title=(title or "").strip() or parsed.title,
            source_metadata=parsed.source_metadata,
            source_type=parsed.format,
            access_context=access_context,
            collection_id=collection_id,
            source_url=canonical_url,
            final_url=None,
            content_sha256=parsed.sha256,
            content_fingerprint=None,
            extracted_at=extracted_at,
            language=None,
            status="active",
            chunks=chunks,
            source_text=parsed.markdown,
            access_labels=access_context.permitted_access_labels,
            chunk_strategy="semantic",
            chunk_max_tokens=max_tokens,
            chunk_overlap_tokens=overlap_tokens,
        )
    )
    await _embed_ingested_chunks(client, ingested)
    return UploadIngestResult(ingested=ingested, parsed=parsed, filename=name)
