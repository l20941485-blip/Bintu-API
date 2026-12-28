"""Orchestrate the shared scrape extraction workflow.

This service owns the fetch -> robots -> cache -> extract boundary. Its
collaborators are injected by the caller, keeping this module independent of
FastAPI request objects, concrete cache implementations, and database clients.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import re
import time
from datetime import UTC, datetime

from bintu.common.fetch import FetchedHTML, compute_approx_tokens
from bintu.common.resolution import (
    ResolvedTarget,
    prepare_fetch_target,
    refresh_resolved_target,
)
from bintu.extraction.builder import build_cached_markdown
from bintu.extraction.cache_policy import (
    compute_cache_key,
    is_cacheable,
    is_persistent_cache_enabled,
    resolve_extraction_cap,
)
from bintu.extraction.cache_store import CachedMarkdown
from bintu.extraction.cacheaccess import (
    should_read_persistent_cache,
    should_write_persistent_cache,
)
from bintu.extraction.cleaner import (
    normalize_markdown,
    remove_terminal_sections,
    strip_noise_lines,
    suppress_boilerplate_lines,
)
from bintu.extraction.context import decode_source_text
from bintu.extraction.dedupe import dedupe_blocks, dedupe_lines, dedupe_paragraphs
from bintu.extraction.html_extract import ExtractedText, extract_main_content
from bintu.extraction.memory_cache import (
    is_memory_cache_fresh,
    read_memory_cache,
    write_memory_cache,
)
from bintu.extraction.persistent_cache import (
    read_persistent_cache,
    write_persistent_cache,
)
from bintu.extraction.quality import assess_content_quality
from bintu.extraction.quality_policy import (
    ExtractionQualityError,
    QualityPolicy,
    enforce_quality_policy,
)
from bintu.extraction.request_context import ScrapeRequestContext
from bintu.extraction.request_policy import (
    resolve_fetch_strategy,
    validate_link_mode,
)
from bintu.extraction.scrape_options import ScrapeOptions
from bintu.extraction.sections import select_sections
from bintu.extraction.summarizer import build_extractive_summary
from bintu.extraction.summary_cache import (
    log_summary_cache_validation,
    validate_cached_extractive_summary,
)
from bintu.observability import get_or_create_trace_id, record_stage_trace

logger = logging.getLogger("bintu.scrape")


def _count_quality_markdown_sections(text: str) -> tuple[int, int]:
    """Count Markdown headings and those with non-empty body content."""
    lines = text.splitlines()
    headings = [idx for idx, line in enumerate(lines) if re.match(r"^#{1,6}\s+\S", line.strip())]
    if not headings:
        return 0, 0
    complete = 0
    for pos, heading_idx in enumerate(headings):
        end = headings[pos + 1] if pos + 1 < len(headings) else len(lines)
        if "\n".join(lines[heading_idx + 1 : end]).strip():
            complete += 1
    return len(headings), complete


def build_extractive_summary_payload(markdown: str, options) -> dict:
    """Build the extractive-summary payload for one request's options."""
    heading_scope = None
    if options.sections:
        try:
            selection = select_sections(markdown, options.sections, None)
            heading_scope = tuple(section["heading"] for section in selection.sections)
        except Exception:
            heading_scope = None

    summary = build_extractive_summary(
        markdown,
        mode=options.summary_mode,
        sentence_count=options.summary_sentence_count,
        heading_scope=heading_scope,
    )
    return {
        "applied": True,
        "mode": summary.mode,
        "algorithm_version": summary.algorithm_version,
        "source_fingerprint": summary.source_fingerprint,
        "requested_sentence_count": summary.requested_sentence_count,
        "returned_sentence_count": summary.returned_sentence_count,
        "truncated": summary.truncated,
        "sentences": [
            {
                "text": sentence.text,
                "heading_path": list(sentence.heading_path),
                "char_start": sentence.char_start,
                "char_end": sentence.char_end,
                "score": sentence.score,
            }
            for sentence in summary.sentences
        ],
    }


class ScrapeService:
    """Coordinate a scrape request without owning HTTP or persistence details."""

    def __init__(
        self,
        *,
        cache,
        persistent_cache_reader,
        persistent_cache_writer,
        robots_enforcer,
        html_fetcher,
        rendered_html_fetcher,
        text_extractor,
        source_decoder,
        cache_event_logger,
    ) -> None:
        self.cache = cache
        self.persistent_cache_reader = persistent_cache_reader
        self.persistent_cache_writer = persistent_cache_writer
        self.robots_enforcer = robots_enforcer
        self.html_fetcher = html_fetcher
        self.rendered_html_fetcher = rendered_html_fetcher
        self.text_extractor = text_extractor
        self.source_decoder = source_decoder
        self.cache_event_logger = cache_event_logger

    async def _fetch_document(
        self,
        url: str,
        settings: object,
        cache_key: str,
        render_js: bool,
    ) -> tuple[FetchedHTML, ResolvedTarget]:
        """Enforce robots and obtain the document using the configured strategy."""
        resolved_target = prepare_fetch_target(
            url,
            settings,
            render_js=render_js,
        )

        await self.robots_enforcer(url, settings, cache_key[:12])

        strategy = resolve_fetch_strategy(render_js)
        if strategy == "rendered":
            document = await self.rendered_html_fetcher(url, settings)
        else:
            document = await asyncio.to_thread(
                self.html_fetcher,
                url,
                settings,
            )

        return document, refresh_resolved_target(resolved_target, document)

    async def fetch_and_extract(
        self,
        context: ScrapeRequestContext,
        url: str,
        options: ScrapeOptions,
    ) -> tuple[FetchedHTML | None, CachedMarkdown, str, bool]:
        """Fetch, enforce robots, consult caches, and extract markdown."""
        include_nav = options.include_nav
        include_header = options.include_header
        include_footer = options.include_footer
        render_js = options.render_js
        links = options.links
        skip_cache = options.skip_cache
        persist = options.persist
        footnote_url_policy = options.footnote_url_policy
        max_footnote_url_length = options.max_footnote_url_length
        sections = options.sections
        main_content_only = options.main_content_only
        exclude_terminal_sections = options.exclude_terminal_sections

        validate_link_mode(links)

        settings = context.settings
        extraction_cap = resolve_extraction_cap(settings)
        persistent_cache_enabled = is_persistent_cache_enabled(
            settings,
            links,
            main_content_only,
        )
        cacheable = is_cacheable(url)
        database_client = context.database_client
        result = None
        document = None
        cache_layer = "none"
        revalidated = False
        request_id = context.request_id

        if should_read_persistent_cache(
            database_client,
            persistent_cache_enabled,
            cacheable,
            skip_cache,
            sections,
        ):
            result = await read_persistent_cache(
                database_client,
                url,
                render_js,
                include_nav,
                include_header,
                include_footer,
                self.persistent_cache_reader,
                request_id=request_id,
            )

        cache_key = compute_cache_key(
            render_js=options.render_js,
            links=options.links,
            url=url,
            include_nav=include_nav,
            include_header=include_header,
            include_footer=include_footer,
            main_content_only=main_content_only,
            exclude_terminal_sections=exclude_terminal_sections,
        )

        if result is not None:
            cache_lookup_started = time.perf_counter()
            summary_payload = result.content_cleaning.get("extractive_summary") if result.content_cleaning else None
            summary_validation = validate_cached_extractive_summary(
                result.markdown,
                summary_payload,
            )
            log_summary_cache_validation(summary_validation)

            if summary_validation.status != "valid" and summary_payload is not None:
                result.content_cleaning.pop("extractive_summary", None)

            # Summaries depend on the request (mode, count, sections), which the
            # cache key does not cover, so never replay a stored one.
            if result.content_cleaning is None and options.summary_mode != "none":
                result = dataclasses.replace(result, content_cleaning={})
            if result.content_cleaning is not None:
                result.content_cleaning.pop("extractive_summary", None)
                if options.summary_mode != "none":
                    rebuilt_summary = build_extractive_summary_payload(result.markdown, options)
                    result.content_cleaning["extractive_summary"] = rebuilt_summary

            cache_layer = "persistent"
            record_stage_trace(
                request_id=request_id,
                trace_id=get_or_create_trace_id(request_id),
                stage="cache_lookup",
                status="hit",
                duration_ms=(time.perf_counter() - cache_lookup_started) * 1000.0,
                cache_layer=cache_layer,
                tokens_returned=getattr(result, "tokens", None),
            )
            self.cache_event_logger(
                event="cache_hit",
                url=url,
                request_id=request_id,
                layer=cache_layer,
            )
            return document, result, cache_layer, revalidated

        memory_lookup_started = time.perf_counter()
        memory_entry = await read_memory_cache(
            self.cache,
            cache_key,
            skip_cache,
            sections,
        )

        memory_cache_fresh = memory_entry is not None and is_memory_cache_fresh(
            memory_entry.extracted_at,
            ttl_seconds=settings.cache_ttl_seconds,
        )

        fresh_memory_hit = memory_entry is not None and memory_cache_fresh
        memory_lookup_duration_ms = (time.perf_counter() - memory_lookup_started) * 1000.0

        if fresh_memory_hit:
            document = memory_entry.document
            cache_layer = "memory"
            record_stage_trace(
                request_id=request_id,
                trace_id=get_or_create_trace_id(request_id),
                stage="cache_lookup",
                status="hit",
                duration_ms=memory_lookup_duration_ms,
                cache_layer=cache_layer,
                tokens_returned=compute_approx_tokens((self.source_decoder or decode_source_text)(document)),
            )
            self.cache_event_logger(
                event="cache_hit",
                url=url,
                request_id=request_id,
                layer=cache_layer,
            )
        else:
            if memory_entry is not None:
                record_stage_trace(
                    request_id=request_id,
                    trace_id=get_or_create_trace_id(request_id),
                    stage="cache_lookup",
                    status="stale",
                    duration_ms=memory_lookup_duration_ms,
                    cache_layer="memory",
                )
                self.cache_event_logger(
                    event="stale_cache_refresh",
                    url=url,
                    request_id=request_id,
                    layer="memory",
                )
            else:
                record_stage_trace(
                    request_id=request_id,
                    trace_id=get_or_create_trace_id(request_id),
                    stage="cache_lookup",
                    status="miss",
                    duration_ms=memory_lookup_duration_ms,
                    cache_layer="none",
                )
                self.cache_event_logger(
                    event="cache_miss",
                    url=url,
                    request_id=request_id,
                    layer="none",
                )

            fetch_started = time.perf_counter()
            fetch_status = "success"
            try:
                document, _resolved_target = await self._fetch_document(
                    url,
                    settings,
                    cache_key,
                    render_js,
                )
            except Exception:
                if memory_entry is None or skip_cache:
                    record_stage_trace(
                        request_id=request_id,
                        trace_id=get_or_create_trace_id(request_id),
                        stage="fetch",
                        status="error",
                        duration_ms=(time.perf_counter() - fetch_started) * 1000.0,
                        cache_layer=cache_layer,
                    )
                    raise

                document = memory_entry.document
                cache_layer = "memory"
                revalidated = True
                fetch_status = "fallback"
                self.cache_event_logger(
                    event="stale_cache_fallback",
                    url=url,
                    request_id=request_id,
                    layer=cache_layer,
                )
            record_stage_trace(
                request_id=request_id,
                trace_id=get_or_create_trace_id(request_id),
                stage="fetch",
                status=fetch_status,
                duration_ms=(time.perf_counter() - fetch_started) * 1000.0,
                cache_layer=cache_layer,
            )

        extracted_at = datetime.now(UTC).isoformat() if cache_layer == "none" else memory_entry.extracted_at

        extraction_started = time.perf_counter()
        cleaned_text = ""
        cleaning_applied = False
        terminal_sections_removed = 0
        if main_content_only:
            cleaned_text, cleaning_applied = extract_main_content(
                document.body,
                extraction_cap,
                document.charset,
                document.final_url or url,
                links=options.links,
                footnote_url_policy=options.footnote_url_policy,
                max_footnote_url_length=options.max_footnote_url_length,
            )

            if cleaning_applied and exclude_terminal_sections and not sections:
                cleaned_text, terminal_sections_removed = remove_terminal_sections(cleaned_text)

        if cleaning_applied:
            extracted = ExtractedText(
                text=cleaned_text,
                truncated=False,
            )
        else:
            extracted = self.text_extractor(
                document.body,
                extraction_cap,
                include_nav=options.include_nav,
                include_header=options.include_header,
                include_footer=options.include_footer,
                from_encoding=document.charset,
                base_url=document.final_url or url,
                links=options.links,
                footnote_url_policy=options.footnote_url_policy,
                max_footnote_url_length=options.max_footnote_url_length,
            )

        pre_cleaning_characters = len(extracted.text)

        cleaned_text = strip_noise_lines(extracted.text)
        cleaned_text = normalize_markdown(cleaned_text)
        cleaned_text, deduplicated_count = dedupe_blocks(cleaned_text)
        cleaned_text, repeated_paragraphs_removed = dedupe_paragraphs(cleaned_text)
        cleaned_text, repeated_lines_removed = dedupe_lines(cleaned_text)
        deduplicated_count += repeated_paragraphs_removed + repeated_lines_removed
        cleaned_text, boilerplate_lines_removed = suppress_boilerplate_lines(cleaned_text)
        record_stage_trace(
            request_id=request_id,
            trace_id=get_or_create_trace_id(request_id),
            stage="content_extraction",
            status="success",
            duration_ms=(time.perf_counter() - extraction_started) * 1000.0,
            cache_layer=cache_layer,
            tokens_returned=compute_approx_tokens(cleaned_text),
        )

        cleaning_applied = cleaning_applied or terminal_sections_removed > 0 or boilerplate_lines_removed > 0
        content_cleaning = {
            "applied": cleaning_applied,
            "strategy": (
                "main_content"
                if cleaning_applied and boilerplate_lines_removed == 0
                else "boilerplate_suppression"
                if boilerplate_lines_removed > 0
                else "standard"
            ),
            "boilerplate_lines_removed": boilerplate_lines_removed,
            "terminal_sections_removed": terminal_sections_removed,
            "deduplicated_count": deduplicated_count,
        }

        if options.summary_mode != "none":
            summary_started = time.perf_counter()
            summary_payload_for_request = build_extractive_summary_payload(
                cleaned_text,
                options,
            )
            record_stage_trace(
                request_id=request_id,
                trace_id=get_or_create_trace_id(request_id),
                stage="extractive_summary",
                status="success",
                duration_ms=(time.perf_counter() - summary_started) * 1000.0,
                cache_layer=cache_layer,
                tokens_returned=compute_approx_tokens(cleaned_text),
            )
            content_cleaning["extractive_summary"] = summary_payload_for_request

        extracted = ExtractedText(
            text=cleaned_text,
            truncated=extracted.truncated,
        )

        if cache_layer == "none":
            policy_mode = getattr(settings, "quality_policy_mode", "observe")
            minimum_score = getattr(settings, "quality_minimum_score", 0.0)
            min_extracted_tokens = getattr(settings, "quality_min_extracted_tokens", 0)
            min_yield_ratio = getattr(settings, "quality_min_yield_ratio", 0.0)
            extracted_tokens = compute_approx_tokens(cleaned_text)
            html_tokens = compute_approx_tokens((self.source_decoder or decode_source_text)(document))
            total_sections, complete_sections = _count_quality_markdown_sections(cleaned_text)
            quality_assessment = assess_content_quality(
                extracted_characters=len(cleaned_text),
                boilerplate_characters=0,
                pre_cleaning_characters=pre_cleaning_characters,
                total_sections=total_sections,
                complete_sections=complete_sections,
            )
            policy_started = time.perf_counter()
            try:
                enforce_quality_policy(
                    text=cleaned_text,
                    extracted_tokens=extracted_tokens,
                    html_tokens=html_tokens,
                    quality=quality_assessment,
                    policy=QualityPolicy(
                        mode=policy_mode,
                        minimum_score=minimum_score,
                    ),
                    min_extracted_tokens=min_extracted_tokens if min_extracted_tokens > 0 else None,
                    min_yield_ratio=min_yield_ratio if min_yield_ratio > 0.0 else None,
                )
            except ExtractionQualityError:
                duration_ms = (time.perf_counter() - policy_started) * 1000.0
                record_stage_trace(
                    request_id=request_id,
                    trace_id=get_or_create_trace_id(request_id),
                    stage="quality_policy",
                    status="rejected",
                    duration_ms=duration_ms,
                    cache_layer=cache_layer,
                    quality_score=getattr(quality_assessment, "score", None),
                    tokens_returned=extracted_tokens,
                )
                raise
            record_stage_trace(
                request_id=request_id,
                trace_id=get_or_create_trace_id(request_id),
                stage="quality_policy",
                status="passed",
                duration_ms=(time.perf_counter() - policy_started) * 1000.0,
                cache_layer=cache_layer,
                quality_score=getattr(quality_assessment, "score", None),
                tokens_returned=extracted_tokens,
            )

        mem_write_started = time.perf_counter()
        write_memory_cache(
            self.cache,
            cache_key,
            document,
            cache_layer,
            cleaned_text,
            extracted_at,
        )
        record_stage_trace(
            request_id=request_id,
            trace_id=get_or_create_trace_id(request_id),
            stage="cache_write",
            status="success",
            duration_ms=(time.perf_counter() - mem_write_started) * 1000.0,
            cache_layer="memory",
            tokens_returned=compute_approx_tokens(cleaned_text),
        )

        result = build_cached_markdown(
            document,
            extracted,
            url,
            extracted_at=extracted_at,
            decode_source_text_fn=self.source_decoder,
            content_cleaning=content_cleaning,
            pre_cleaning_characters=pre_cleaning_characters,
        )

        if not fresh_memory_hit and should_write_persistent_cache(
            database_client,
            persistent_cache_enabled,
            cacheable,
            persist,
        ):
            from bintu.security.credentials import redact_cache_url

            persist_write_started = time.perf_counter()
            await write_persistent_cache(
                database_client,
                redact_cache_url(url),
                render_js,
                include_nav,
                include_header,
                include_footer,
                result,
                self.persistent_cache_writer,
                request_id=request_id,
            )
            record_stage_trace(
                request_id=request_id,
                trace_id=get_or_create_trace_id(request_id),
                stage="cache_write",
                status="success",
                duration_ms=(time.perf_counter() - persist_write_started) * 1000.0,
                cache_layer="persistent",
                tokens_returned=getattr(result, "tokens", None),
            )

        return document, result, cache_layer, revalidated
