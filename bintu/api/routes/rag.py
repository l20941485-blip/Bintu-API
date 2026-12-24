"""Grounded RAG answer endpoint for the Bintu API."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request, Security

from bintu.access.docs import docs_access_context
from bintu.access.models import AccessContext
from bintu.api import scrape_adapter as routes_common
from bintu.api.dependencies import (
    authenticate_principal,
    authorize_access,
    require_access_context,
)
from bintu.api.schemas import (
    ErrorResponse,
    MobileRagAnswerRequest,
    MobileRagChunkPreview,
    MobileRagDocument,
    MobileRagDocumentDeleteResponse,
    MobileRagDocumentDetailResponse,
    MobileRagDocumentMetadata,
    MobileRagDocumentRefreshRequest,
    MobileRagDocumentsResponse,
    MobileRagIngestedChunk,
    MobileRagIngestRequest,
    MobileRagIngestResponse,
    MobileRagRevisionMetadata,
    RagAnswerCitation,
    RagAnswerRequest,
    RagAnswerResponse,
    RagDocsAnswerRequest,
    RagDocsIngestRequest,
)
from bintu.api.scrape_adapter import fetch_and_extract
from bintu.audit.hooks import (
    record_answer_audit,
    record_ingest_audit,
    record_public_answer_audit,
    record_service_ingest_audit,
)
from bintu.extraction.rag_chunking import split_semantic_chunks
from bintu.metering.enforcement import enforce_entitlement
from bintu.metering.models import UsageEvent
from bintu.metering.service import queue_usage_event
from bintu.rag.answer import RagAnswerService
from bintu.rag.ingestion import RagIngestionService
from bintu.rag.ingestion_workflow import ingest_url_to_knowledge_core
from bintu.rag.observability import LoggingRagAnswerObserver
from bintu.rag.retrieval import RagRetrievalService
from bintu.rag.supabase import (
    SupabaseChunkRepository,
    SupabaseDocumentDeletionRepository,
    SupabaseDocumentDetailRepository,
    SupabaseDocumentRepository,
    SupabaseRevisionSourceRepository,
)
from bintu.rag.supabase_retrieval import SupabaseRetrievalRepository
from bintu.security.auth import (
    api_key_scheme,
    bearer_scheme,
    verify_docs_api_access,
)

router = APIRouter(tags=["RAG"])


def _queue_usage(
    request: Request,
    access_context: AccessContext,
    *,
    feature: str,
) -> None:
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


@router.post(
    "/api/v1/rag/answers",
    response_model=RagAnswerResponse,
    summary="Answer a question from retrieved knowledge",
    description=(
        "Retrieves authorized knowledge chunks and returns a grounded, extractive answer with chunk-level citations."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (400, 401, 403, 422, 429, 503)},
    dependencies=[Security(api_key_scheme, scopes=[])],
)
async def answer_question(
    request: Request,
    payload: RagAnswerRequest,
) -> RagAnswerResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            action="answer",
            organization_id=payload.organization_id,
            collection_id=payload.collection_id,
        )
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

    identity = routes_common.rate_limit_identity(request, settings)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        identity,
    )

    await enforce_entitlement(request, principal, "rag.answer")

    repository = SupabaseRetrievalRepository(supabase_client)
    retrieval = RagRetrievalService(repository)
    answer_service = RagAnswerService(
        retrieval,
        revision_source_repository=SupabaseRevisionSourceRepository(supabase_client),
        observer=LoggingRagAnswerObserver(),
    )

    answer = await answer_service.answer(
        query=payload.query,
        limit=payload.limit,
        access_context=access_context,
        document_id=payload.document_id,
    )
    _queue_usage(request, access_context, feature="rag.answer")
    await record_answer_audit(
        getattr(request.app.state, "supabase_client", None),
        principal,
        access_context,
        answer,
    )

    citation_metadata = await _citation_source_metadata(request, answer)
    return RagAnswerResponse(
        answer=answer.answer,
        insufficient_evidence=answer.insufficient_evidence,
        abstention_reason=answer.abstention_reason,
        evidence_score=answer.evidence_score,
        evidence_confidence=answer.confidence,
        related_passages=_related_passage_models(answer, citation_metadata),
        citations=[
            RagAnswerCitation(
                chunk_id=citation.chunk_id,
                revision_id=citation.revision_id,
                document_id=citation.document_id,
                source_url=citation.source_url,
                final_url=citation.final_url,
                heading_path=list(citation.heading_path),
                char_start=citation.char_start,
                char_end=citation.char_end,
                chunk_char_start=citation.chunk_char_start,
                chunk_char_end=citation.chunk_char_end,
                quote=citation.quote,
                citation_origin=citation.citation_origin,
                verification_status=citation.verification_status,
                source_metadata=citation_metadata.get(citation.document_id),
            )
            for citation in answer.citations
        ],
    )


@router.post(
    "/api/v1/mobile/rag/answers",
    response_model=RagAnswerResponse,
    summary="Answer a question from a signed-in user's knowledge",
    description=(
        "Requires an Authorization Bearer token from the configured Supabase "
        "project. Returns public knowledge and knowledge owned by the "
        "authenticated user, with chunk-level citations."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (400, 401, 403, 422, 429, 503)},
    dependencies=[Security(bearer_scheme, scopes=[])],
)
async def mobile_answer_question(
    request: Request,
    payload: MobileRagAnswerRequest,
) -> RagAnswerResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            organization_id=payload.organization_id,
            collection_id=payload.collection_id,
        )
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

    identity = routes_common.rate_limit_identity(request, settings)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        identity,
    )

    await enforce_entitlement(request, principal, "rag.answer")

    repository = SupabaseRetrievalRepository(supabase_client)
    retrieval = RagRetrievalService(repository)
    answer_service = RagAnswerService(
        retrieval,
        revision_source_repository=SupabaseRevisionSourceRepository(supabase_client),
        observer=LoggingRagAnswerObserver(),
    )

    answer = await answer_service.answer(
        query=payload.query,
        limit=payload.limit,
        access_context=access_context,
        document_id=payload.document_id,
    )
    _queue_usage(request, access_context, feature="rag.answer")
    await record_answer_audit(
        getattr(request.app.state, "supabase_client", None),
        principal,
        access_context,
        answer,
    )

    citation_metadata = await _citation_source_metadata(request, answer)
    return RagAnswerResponse(
        answer=answer.answer,
        insufficient_evidence=answer.insufficient_evidence,
        abstention_reason=answer.abstention_reason,
        evidence_score=answer.evidence_score,
        evidence_confidence=answer.confidence,
        related_passages=_related_passage_models(answer, citation_metadata),
        citations=[
            RagAnswerCitation(
                chunk_id=citation.chunk_id,
                revision_id=citation.revision_id,
                document_id=citation.document_id,
                source_url=citation.source_url,
                final_url=citation.final_url,
                heading_path=list(citation.heading_path),
                char_start=citation.char_start,
                char_end=citation.char_end,
                chunk_char_start=citation.chunk_char_start,
                chunk_char_end=citation.chunk_char_end,
                quote=citation.quote,
                citation_origin=citation.citation_origin,
                verification_status=citation.verification_status,
                source_metadata=citation_metadata.get(citation.document_id),
            )
            for citation in answer.citations
        ],
    )


@router.post(
    "/api/v1/mobile/rag/ingest",
    response_model=MobileRagIngestResponse,
    summary="Ingest a public web page into the signed-in user's knowledge core",
    description=(
        "Fetches a public page, extracts readable content, creates semantic "
        "chunks, and persists an immutable revision for the authenticated user."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (400, 401, 403, 422, 429, 502, 503, 504)},
    dependencies=[Security(bearer_scheme, scopes=[])],
)
async def mobile_ingest_knowledge(
    request: Request,
    payload: MobileRagIngestRequest,
) -> MobileRagIngestResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            action="ingest",
            organization_id=payload.organization_id,
            collection_id=payload.collection_id,
        )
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

    ingested = await ingest_url_to_knowledge_core(
        request,
        settings,
        payload.url,
        access_context=access_context,
        collection_id=payload.collection_id,
        max_tokens=payload.max_tokens,
        overlap_tokens=payload.overlap_tokens,
        skip_cache=False,
        extract_fn=fetch_and_extract,
        chunk_fn=split_semantic_chunks,
        chunk_repository_cls=SupabaseChunkRepository,
        ingestion_service_cls=RagIngestionService,
    )
    await record_ingest_audit(
        supabase_client,
        principal,
        access_context,
        document_id=ingested.document.document_id,
        revision_id=ingested.revision_id,
        detail={
            "source": "url",
            "route": "mobile_ingest",
            "chunk_count": len(ingested.chunks),
        },
    )
    _queue_usage(request, access_context, feature="rag.ingest")

    return MobileRagIngestResponse(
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
    )


@router.post(
    "/api/v1/rag/docs/answers",
    response_model=RagAnswerResponse,
    summary="Answer a question from Bintu documentation",
    description=(
        "Retrieves authorized Bintu documentation chunks and returns a "
        "grounded, extractive answer with chunk-level citations."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (400, 401, 403, 422, 429, 503)},
    dependencies=[Security(api_key_scheme, scopes=[])],
)
async def answer_documentation_question(
    request: Request,
    payload: RagDocsAnswerRequest,
) -> RagAnswerResponse:
    settings = request.app.state.settings
    verify_docs_api_access(request, settings)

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

    identity = routes_common.rate_limit_identity(request, settings)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        identity,
    )

    repository = SupabaseRetrievalRepository(supabase_client)
    retrieval = RagRetrievalService(repository)
    answer_service = RagAnswerService(
        retrieval,
        revision_source_repository=SupabaseRevisionSourceRepository(supabase_client),
        observer=LoggingRagAnswerObserver(),
    )

    answer = await answer_service.answer(
        query=payload.query,
        limit=payload.limit,
        access_context=docs_access_context(),
    )
    await record_public_answer_audit(
        supabase_client,
        identity,
        docs_access_context(),
        answer,
        action="docs.answer",
    )

    citation_metadata = await _citation_source_metadata(request, answer)
    return RagAnswerResponse(
        answer=answer.answer,
        insufficient_evidence=answer.insufficient_evidence,
        abstention_reason=answer.abstention_reason,
        evidence_score=answer.evidence_score,
        evidence_confidence=answer.confidence,
        related_passages=_related_passage_models(answer, citation_metadata),
        citations=[
            RagAnswerCitation(
                chunk_id=citation.chunk_id,
                revision_id=citation.revision_id,
                document_id=citation.document_id,
                source_url=citation.source_url,
                final_url=citation.final_url,
                heading_path=list(citation.heading_path),
                char_start=citation.char_start,
                char_end=citation.char_end,
                chunk_char_start=citation.chunk_char_start,
                chunk_char_end=citation.chunk_char_end,
                quote=citation.quote,
                citation_origin=citation.citation_origin,
                verification_status=citation.verification_status,
                source_metadata=citation_metadata.get(citation.document_id),
            )
            for citation in answer.citations
        ],
    )


@router.post(
    "/api/v1/rag/docs/ingest",
    response_model=MobileRagIngestResponse,
    summary="Ingest a public documentation page into the docs collection",
    description=(
        "Fetches a public documentation page, extracts readable content, "
        "creates semantic chunks, and persists an immutable revision in the "
        "docs knowledge collection."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (400, 401, 403, 422, 429, 502, 503, 504)},
    dependencies=[Security(api_key_scheme, scopes=[])],
)
async def ingest_documentation(
    request: Request,
    payload: RagDocsIngestRequest,
) -> MobileRagIngestResponse:
    settings = request.app.state.settings
    verify_docs_api_access(request, settings)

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

    ingested = await ingest_url_to_knowledge_core(
        request,
        settings,
        payload.url,
        access_context=docs_access_context(),
        max_tokens=payload.max_tokens,
        overlap_tokens=payload.overlap_tokens,
        skip_cache=False,
        extract_fn=fetch_and_extract,
        chunk_fn=split_semantic_chunks,
        chunk_repository_cls=SupabaseChunkRepository,
        ingestion_service_cls=RagIngestionService,
    )
    await record_service_ingest_audit(
        supabase_client,
        docs_access_context(),
        document_id=ingested.document.document_id,
        revision_id=ingested.revision_id,
        detail={
            "source": "url",
            "route": "docs_ingest",
            "chunk_count": len(ingested.chunks),
        },
    )

    return MobileRagIngestResponse(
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
    )


@router.get(
    "/api/v1/mobile/rag/documents",
    response_model=MobileRagDocumentsResponse,
    summary="List the signed-in user's knowledge documents",
    description=("Returns a paginated list of knowledge documents owned by the authenticated Supabase user."),
    responses={status_code: {"model": ErrorResponse} for status_code in (401, 403, 429, 503)},
    dependencies=[Security(bearer_scheme, scopes=[])],
)
async def list_mobile_rag_documents(
    request: Request,
    limit: int = 20,
    offset: int = 0,
    organization_id: str | None = None,
    collection_id: str | None = None,
) -> MobileRagDocumentsResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            organization_id=organization_id,
            collection_id=collection_id,
        )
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

    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_limit",
                "message": "limit must be between 1 and 100.",
                "hint": "Pass limit between 1 and 100.",
            },
        )

    if offset < 0:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_offset",
                "message": "offset must not be negative.",
                "hint": "Pass a non-negative offset (0 or greater).",
            },
        )

    identity = routes_common.rate_limit_identity(request, settings)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        identity,
    )

    repository = SupabaseDocumentRepository(supabase_client)
    documents, total = await repository.list_documents(
        access_context=access_context,
        limit=limit,
        offset=offset,
    )

    return MobileRagDocumentsResponse(
        documents=[
            MobileRagDocument(
                document_id=document.document_id,
                canonical_url=document.canonical_url,
                title=document.title,
                source_type=document.source_type,
                created_at=document.created_at,
                updated_at=document.updated_at,
                revision_count=document.revision_count,
                chunk_count=document.chunk_count,
                source_metadata=document.source_metadata,
            )
            for document in documents
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.delete(
    "/api/v1/mobile/rag/documents/{document_id}",
    response_model=MobileRagDocumentDeleteResponse,
    summary="Delete a signed-in user's knowledge document",
    description=(
        "Deletes a knowledge document owned by the authenticated Supabase user, including its revisions and chunks."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (401, 403, 404, 429, 503)},
    dependencies=[Security(bearer_scheme, scopes=[])],
)
async def delete_mobile_rag_document(
    request: Request,
    document_id: str,
    organization_id: str | None = None,
    collection_id: str | None = None,
) -> MobileRagDocumentDeleteResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            action="delete",
            organization_id=organization_id,
            collection_id=collection_id,
        )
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

    identity = routes_common.rate_limit_identity(request, settings)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        identity,
    )

    repository = SupabaseDocumentDeletionRepository(supabase_client)
    deleted = await repository.delete_document(
        access_context=access_context,
        document_id=document_id,
    )

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "document_not_found",
                "message": "The requested knowledge document was not found.",
                "hint": "Verify the document_id or list stored documents first.",
            },
        )

    return MobileRagDocumentDeleteResponse(
        document_id=document_id,
        deleted=True,
    )


@router.get(
    "/api/v1/mobile/rag/documents/{document_id}",
    response_model=MobileRagDocumentDetailResponse,
    summary="Get a signed-in user's knowledge document",
    description=(
        "Returns metadata and bounded chunk previews for a knowledge document owned by the authenticated Supabase user."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (401, 403, 404, 429, 503)},
    dependencies=[Security(bearer_scheme, scopes=[])],
)
async def get_mobile_rag_document(
    request: Request,
    document_id: str,
    organization_id: str | None = None,
    collection_id: str | None = None,
) -> MobileRagDocumentDetailResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            organization_id=organization_id,
            collection_id=collection_id,
        )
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

    identity = routes_common.rate_limit_identity(request, settings)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        identity,
    )

    repository = SupabaseDocumentDetailRepository(supabase_client)
    details = await repository.get_document_details(
        access_context=access_context,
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

    document = details["document"]
    revision = details["revision"]
    chunks = details.get("chunks", [])

    return MobileRagDocumentDetailResponse(
        document=MobileRagDocumentMetadata(
            document_id=document["document_id"],
            canonical_url=document["canonical_url"],
            title=document.get("title"),
            source_type=document["source_type"],
            created_at=document["created_at"],
            updated_at=document["updated_at"],
        ),
        revision=MobileRagRevisionMetadata(
            revision_id=revision["revision_id"],
            source_url=revision["source_url"],
            final_url=revision.get("final_url"),
            extracted_at=revision["extracted_at"],
            status=revision["status"],
        ),
        chunk_count=len(chunks),
        chunks=[
            MobileRagChunkPreview(
                chunk_id=chunk["chunk_id"],
                chunk_index=chunk["chunk_index"],
                heading_path=chunk.get("heading_path") or [],
                preview=chunk["preview"],
            )
            for chunk in chunks
        ],
    )


@router.post(
    "/api/v1/mobile/rag/documents/{document_id}/refresh",
    response_model=MobileRagIngestResponse,
    summary="Refresh a signed-in user's knowledge document",
    description=(
        "Re-fetches the document's canonical URL, extracts current content, "
        "creates a new immutable revision, and replaces the active chunk set."
    ),
    responses={status_code: {"model": ErrorResponse} for status_code in (401, 403, 404, 422, 429, 502, 503, 504)},
    dependencies=[Security(bearer_scheme, scopes=[])],
)
async def refresh_mobile_rag_document(
    request: Request,
    document_id: str,
    payload: MobileRagDocumentRefreshRequest,
) -> MobileRagIngestResponse:
    settings = request.app.state.settings
    principal = await authenticate_principal(request)
    access_context = require_access_context(
        await authorize_access(
            request,
            principal,
            action="refresh",
            organization_id=payload.organization_id,
            collection_id=payload.collection_id,
        )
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
    details = await detail_repository.get_document_details(
        access_context=access_context,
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

    raw_canonical_url = details.get("document", {}).get("canonical_url")
    canonical_url = raw_canonical_url.strip() if isinstance(raw_canonical_url, str) else ""
    if not canonical_url:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_canonical_url",
                "message": "Document does not have a valid canonical_url to refresh.",
                "hint": "Re-ingest the document with a valid URL before refreshing.",
            },
        )

    identity = routes_common.rate_limit_identity(request, settings)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        identity,
    )

    ingested = await ingest_url_to_knowledge_core(
        request,
        settings,
        canonical_url,
        access_context=access_context,
        collection_id=payload.collection_id,
        max_tokens=payload.max_tokens,
        overlap_tokens=payload.overlap_tokens,
        skip_cache=getattr(payload, "skip_cache", False),
        extract_fn=fetch_and_extract,
        chunk_fn=split_semantic_chunks,
        chunk_repository_cls=SupabaseChunkRepository,
        ingestion_service_cls=RagIngestionService,
    )
    await record_ingest_audit(
        supabase_client,
        principal,
        access_context,
        document_id=ingested.document.document_id,
        revision_id=ingested.revision_id,
        detail={
            "source": "url",
            "route": "mobile_refresh",
            "chunk_count": len(ingested.chunks),
            "refreshed_document_id": document_id,
        },
    )

    return MobileRagIngestResponse(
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
    )


async def _citation_source_metadata(request: Request, answer) -> dict[str, dict]:
    """Bibliographic metadata for documents cited by an already-authorized answer."""
    from bintu.rag.supabase import load_source_metadata

    client = getattr(request.app.state, "supabase_client", None)
    document_ids = sorted({citation.document_id for citation in answer.citations})
    if client is None or not document_ids:
        return {}
    return await load_source_metadata(client, document_ids)


def _related_passage_models(answer, citation_metadata):
    return [
        RagAnswerCitation(
            chunk_id=citation.chunk_id,
            revision_id=citation.revision_id,
            document_id=citation.document_id,
            source_url=citation.source_url,
            final_url=citation.final_url,
            heading_path=list(citation.heading_path),
            char_start=citation.char_start,
            char_end=citation.char_end,
            chunk_char_start=citation.chunk_char_start,
            chunk_char_end=citation.chunk_char_end,
            quote=citation.quote,
            citation_origin=citation.citation_origin,
            verification_status=citation.verification_status,
            source_metadata=citation_metadata.get(citation.document_id),
        )
        for citation in answer.related_passages
    ]
