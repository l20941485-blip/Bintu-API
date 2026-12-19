"""Upload endpoint: parse a file into the knowledge core with the same guarantees as URL ingestion."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, Request, Security, UploadFile

from bintu.access.models import AccessContext
from bintu.api import scrape_adapter as routes_common
from bintu.api.dependencies import (
    authenticate_principal,
    authorize_access,
    require_access_context,
)
from bintu.api.schemas import ErrorResponse, MobileRagIngestedChunk, RagUploadResponse
from bintu.audit.hooks import record_ingest_audit
from bintu.documents.limits import DEFAULT_LIMITS
from bintu.documents.workflow import ingest_upload_to_knowledge_core
from bintu.metering.models import UsageEvent
from bintu.metering.service import queue_usage_event
from bintu.rag.ingestion import RagIngestionService
from bintu.rag.supabase import SupabaseChunkRepository
from bintu.security.auth import api_key_scheme

router = APIRouter(tags=["RAG"])

_READ_BLOCK = 1024 * 1024
_MULTIPART_OVERHEAD = 1024 * 1024


def _queue_usage(request: Request, access_context: AccessContext, *, feature: str) -> None:
    queue_usage_event(
        request,
        UsageEvent.now(
            identity=access_context.user_id,
            organization_id=access_context.organization_id,
            source="rest",
            feature=feature,
            quantity=1,
        ),
    )


def _too_large(limit: int) -> HTTPException:
    return HTTPException(
        status_code=413,
        detail={
            "code": "file_too_large",
            "message": "The file exceeds the maximum upload size.",
            "hint": f"Maximum size is {limit} bytes.",
        },
    )


async def _read_capped(upload: UploadFile, limit: int) -> bytes:
    buffer = bytearray()
    while True:
        block = await upload.read(_READ_BLOCK)
        if not block:
            return bytes(buffer)
        buffer += block
        if len(buffer) > limit:
            raise _too_large(limit)


@router.post(
    "/api/v1/rag/documents/upload",
    response_model=RagUploadResponse,
    summary="Upload a document into the knowledge core",
    description=(
        "Accepts a PDF, DOCX, XLSX, Markdown, text or CSV file, extracts its "
        "text, creates semantic chunks, and persists an immutable revision. "
        "Scanned PDFs without a text layer are rejected until OCR is supported. "
        "Re-uploading the same file name in the same scope adds a new revision."
    ),
    responses={
        status_code: {"model": ErrorResponse}
        for status_code in (400, 401, 403, 413, 415, 422, 429, 503, 504)
    },
    dependencies=[Security(api_key_scheme, scopes=[])],
)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    organization_id: str | None = Form(default=None, min_length=1, max_length=100),
    collection_id: str | None = Form(default=None, min_length=1, max_length=100),
    title: str | None = Form(default=None, max_length=300),
    max_tokens: int = Form(default=1000, ge=100, le=50000),
    overlap_tokens: int = Form(default=0, ge=0, le=1000),
) -> RagUploadResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            action="ingest",
            organization_id=organization_id,
            collection_id=collection_id,
        )
    )

    limits = DEFAULT_LIMITS
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limits.max_bytes + _MULTIPART_OVERHEAD:
        raise _too_large(limits.max_bytes)
    try:
        data = await _read_capped(file, limits.max_bytes)
    finally:
        await file.close()

    result = await ingest_upload_to_knowledge_core(
        request,
        filename=file.filename or "",
        data=data,
        access_context=access_context,
        identity=routes_common.rate_limit_identity(request, settings),
        collection_id=collection_id,
        title=title,
        max_tokens=max_tokens,
        overlap_tokens=overlap_tokens,
        limits=limits,
        chunk_repository_cls=SupabaseChunkRepository,
        ingestion_service_cls=RagIngestionService,
    )
    ingested, parsed = result.ingested, result.parsed

    detail: dict[str, object] = {
        "source": "upload",
        "format": parsed.format,
        "byte_count": parsed.byte_count,
        "sha256": parsed.sha256,
        "chunk_count": len(ingested.chunks),
        "truncated": parsed.truncated,
    }
    if parsed.page_count is not None:
        detail["page_count"] = parsed.page_count
    if parsed.sheet_count is not None:
        detail["sheet_count"] = parsed.sheet_count
    await record_ingest_audit(
        getattr(request.app.state, "supabase_client", None),
        principal,
        access_context,
        document_id=ingested.document.document_id,
        revision_id=ingested.revision_id,
        detail=detail,
    )
    _queue_usage(request, access_context, feature="rag.ingest")

    return RagUploadResponse(
        document_id=ingested.document.document_id,
        revision_id=ingested.revision_id,
        chunk_count=len(ingested.chunks),
        chunks=[
            MobileRagIngestedChunk(
                chunk_id=chunk.chunk_id or "",
                chunk_index=chunk.chunk_index,
                chunk_sha256=chunk.chunk_sha256 or "",
            )
            for chunk in ingested.chunks
        ],
        filename=result.filename,
        format=parsed.format,
        byte_count=parsed.byte_count,
        sha256=parsed.sha256,
        page_count=parsed.page_count,
        sheet_count=parsed.sheet_count,
        truncated=parsed.truncated,
    )
