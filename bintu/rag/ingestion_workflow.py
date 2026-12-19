"""Shared URL ingestion helpers and public-URL ingestion workflow."""

from __future__ import annotations

import asyncio
import logging

from fastapi import HTTPException, Request

from bintu.access.models import AccessContext
from bintu.api import scrape_adapter as routes_common
from bintu.api.scrape_adapter import fetch_and_extract
from bintu.extraction.output import sanitize_url
from bintu.extraction.rag_chunking import split_semantic_chunks
from bintu.metering.enforcement import enforce_storage
from bintu.rag.embedding_store import SupabaseEmbeddingStore
from bintu.rag.ingestion import ExtractionIngestionRequest, RagIngestionService
from bintu.rag.models import IngestedRevision
from bintu.rag.supabase import SupabaseChunkRepository
from bintu.rag.supabase_retrieval import _default_embedder
from bintu.settings import Settings

logger = logging.getLogger(__name__)

EMBED_TIMEOUT_SECONDS = 60.0
DEFAULT_INGEST_MAX_TOKENS = 6000
DEFAULT_INGEST_OVERLAP_TOKENS = 1200


async def _embed_ingested_chunks(supabase_client, ingested) -> None:
    """Best-effort: store vectors for new chunks; never fail ingestion."""
    embedder = _default_embedder()
    if embedder is None:
        logger.info(
            "embedding_after_ingest_skipped reason=no_embedder chunks=%d",
            len(ingested.chunks),
        )
        return
    try:
        await asyncio.wait_for(
            SupabaseEmbeddingStore(supabase_client, embedder).store_chunks(ingested.chunks),
            timeout=EMBED_TIMEOUT_SECONDS,
        )
    except TimeoutError:
        logger.warning(
            "embedding_after_ingest_timeout chunks=%d timeout=%.0fs",
            len(ingested.chunks), EMBED_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.warning(
            "embedding_after_ingest_failed chunks=%d error=%s detail=%s",
            len(ingested.chunks), type(exc).__name__, exc, exc_info=True,
        )


async def ingest_url_to_knowledge_core(
    request: Request,
    settings: Settings,
    url: str,
    *,
    access_context: AccessContext | None = None,
    owner_identity: str | None = None,
    access_labels: tuple[str, ...] = (),
    collection_id: str | None = None,
    max_tokens: int = DEFAULT_INGEST_MAX_TOKENS,
    overlap_tokens: int = DEFAULT_INGEST_OVERLAP_TOKENS,
    skip_cache: bool = False,
    extract_fn=fetch_and_extract,
    chunk_fn=split_semantic_chunks,
    chunk_repository_cls=SupabaseChunkRepository,
    ingestion_service_cls=RagIngestionService,
) -> IngestedRevision:
    """Fetch, extract, chunk, and persist a public URL into the RAG store."""
    if access_context is None:
        access_context = AccessContext(
            user_id=owner_identity or "",
            organization_id=None,
            role="personal" if owner_identity else "public",
            permitted_collection_ids=(),
            permitted_access_labels=tuple(access_labels),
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

    if max_tokens < 1:
        raise ValueError("max_tokens must be at least 1")
    if overlap_tokens < 0 or overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be >= 0 and less than max_tokens")

    clean_url = (url or "").strip()
    if not clean_url:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_url",
                "message": "A non-empty URL is required for ingestion.",
                "hint": "Provide a valid HTTP or HTTPS URL and retry.",
            },
        )

    document, result, _cache_layer, _revalidated = await extract_fn(
        request,
        clean_url,
        include_nav=False,
        include_header=False,
        include_footer=False,
        render_js=False,
        links="false",
        skip_cache=skip_cache,
        persist=True,
        mode="chunk",
        max_tokens=max_tokens,
        main_content_only=False,
    )

    markdown_text = getattr(result, "markdown", "") or ""
    if not markdown_text.strip():
        raise HTTPException(
            status_code=422,
            detail={
                "code": "no_ingestable_content",
                "message": "The page did not contain ingestable readable content.",
                "hint": "Check that the target page contains extractable text or try a different URL.",
            },
        )

    source_url = sanitize_url(clean_url)
    final_url = document.final_url if document else source_url
    chunks = chunk_fn(
        markdown_text,
        max_tokens=max_tokens,
        overlap_tokens=overlap_tokens,
        source_url=source_url,
        final_url=final_url,
        content_sha256=result.content_hash,
        extracted_at=result.extracted_at,
    )

    if not chunks:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "no_ingestable_content",
                "message": "The page did not contain ingestable readable content.",
                "hint": "Check that the target page contains extractable text or try a different URL.",
            },
        )

    await enforce_storage(request, access_context, markdown_text)
    repository = chunk_repository_cls(supabase_client)
    ingestion = ingestion_service_cls(repository)
    ingested = await ingestion.ingest(
        ExtractionIngestionRequest(
            canonical_url=source_url,
            title=result.page_title,
            source_metadata=_html_source_metadata(document),
            source_type="web",
            access_context=access_context,
            collection_id=collection_id,
            source_url=source_url,
            final_url=final_url,
            content_sha256=result.content_hash,
            content_fingerprint=result.content_fingerprint,
            extracted_at=result.extracted_at,
            language=None,
            status="active",
            chunks=chunks,
            source_text=markdown_text,
            access_labels=access_context.permitted_access_labels,
            chunk_strategy="semantic",
            chunk_max_tokens=max_tokens,
            chunk_overlap_tokens=overlap_tokens,
        )
    )
    await _embed_ingested_chunks(supabase_client, ingested)
    return ingested


async def ingest_public_knowledge(
    request: Request,
    settings: Settings,
    url: str,
    *,
    access_context: AccessContext,
    max_tokens: int = DEFAULT_INGEST_MAX_TOKENS,
    overlap_tokens: int = DEFAULT_INGEST_OVERLAP_TOKENS,
    skip_cache: bool = False,
) -> IngestedRevision:
    """Fetch, extract, chunk, and persist a public page for one user."""
    return await ingest_url_to_knowledge_core(
        request,
        settings,
        url,
        access_context=access_context,
        max_tokens=max_tokens,
        overlap_tokens=overlap_tokens,
        skip_cache=skip_cache,
    )


def _html_source_metadata(document):
    """Bibliographic metadata from a fetched page, or None. Never raises."""
    body = getattr(document, "body", None)
    if isinstance(body, str):
        body = body.encode("utf-8")
    if not isinstance(body, (bytes, bytearray)) or not body:
        return None
    try:
        from bintu.documents.metadata import from_html_meta
        from bintu.extraction.html_extract import extract_scholarly_meta

        return from_html_meta(extract_scholarly_meta(bytes(body))) or None
    except Exception:
        import logging

        logging.getLogger("bintu.rag").warning("source_metadata_html_failed", exc_info=True)
        return None
