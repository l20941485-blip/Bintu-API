"""Context pipeline: token-counted, cache-aware extraction modes for RAG-ready documents.


Modes:
    scrape    â€" plain readable text (existing behavior), with token count + provenance
    chunk     â€" text split into max_tokens-sized chunks, each with token count,
                ready to drop straight into a vector database
    summarize â€" condensed text truncated to max_tokens (sentence-aware)


Designed for AI-agent context engineering: instead of returning a raw blob of
Markdown, the server reports token counts, chunk boundaries, and cache hits so
agents and callers can budget LLM context precisely.
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import Request

from bintu.common.fetch import FetchedHTML
from bintu.extraction.chunk_location import annotate_chunk_locations
from bintu.extraction.chunk_selection import (
    omitted_sections,
    select_chunks_for_budget,
)
from bintu.extraction.chunker import apply_link_policy, split_into_chunks
from bintu.extraction.fingerprint import compute_content_fingerprint
from bintu.extraction.models import CacheInfo
from bintu.extraction.quality import (
    ContentQualityAssessment,
    assess_content_quality,
    assess_yield,
    detect_boilerplate_characters,
    evaluate_content_quality_policy,
)
from bintu.extraction.rag_chunking import make_chunk_id, split_semantic_chunks
from bintu.extraction.sections import select_sections
from bintu.extraction.summarizer import (
    summarize_text,
    summary_text_from_payload,
)
from bintu.observability import (
    get_or_create_trace_id,
    log_cache_lookup_completed,
    record_cache_tokens_saved,
    record_stage_trace,
)
from bintu.security.auth import rate_limit_identity
from bintu.security.url_safety import sanitize_url
from bintu.settings import Settings

from .encoding import resolve_html_encoding

logger = logging.getLogger("bintu.context")


ContextMode = Literal["scrape", "chunk", "summarize"]

DEFAULT_MAX_TEXT_CHARACTERS = 6_000
MAX_EXTRACTION_CHARACTERS = 200_000


def resolve_effective_char_cap(
    requested_max_tokens: int,
    configured_char_cap: int,
    default_char_cap: int = DEFAULT_MAX_TEXT_CHARACTERS,
) -> int:
    """Resolve the extraction character cap for a request.

    The default character cap is a floor: a larger max_tokens budget may
    raise it. An operator-configured non-default cap is a hard ceiling and
    is never overridden by a caller's token budget.
    """
    if configured_char_cap != default_char_cap:
        return min(configured_char_cap, MAX_EXTRACTION_CHARACTERS)

    if requested_max_tokens <= 0:
        return min(configured_char_cap, MAX_EXTRACTION_CHARACTERS)

    token_derived_cap = requested_max_tokens * 4
    effective_cap = max(configured_char_cap, token_derived_cap)
    return min(effective_cap, MAX_EXTRACTION_CHARACTERS)


# Pitch-name aliases: marketing copy uses "chunked" / "chunk_token_budget"
# while the canonical protocol stays "chunk" / "max_tokens" so existing
# Claude connectors never break. Normalization is case/whitespace tolerant.
from bintu.extraction.cleaner import (
    drop_empty_structure,
    normalize_markdown,
    strip_noise_lines,
    suppress_boilerplate_lines,
)
from bintu.extraction.dedupe import dedupe_blocks
from bintu.extraction.token_budget import truncate_to_token_budget

MODE_ALIASES = {"chunked": "chunk"}


def normalize_mode(value: Any) -> str:
    """Normalize a mode value to its canonical form (case/whitespace tolerant).


    Raises ValueError for unknown modes so callers can reject them with
    HTTP 400 (REST) or JSON-RPC -32602 (MCP) instead of a 500.
    """
    if not isinstance(value, str):
        return value  # type: ignore[return-value]
    cleaned = value.strip().lower()
    canonical = MODE_ALIASES.get(cleaned, cleaned)
    if canonical not in ("scrape", "chunk", "summarize"):
        raise ValueError(f"Unknown context mode: {value!r}")
    return canonical


# Approximate token method: ceil(characters/4) - dependency-free token counting
TOKEN_METHOD = "ceil(characters/4)"


def count_tokens(text: str) -> int:
    """Return an approximate token count for ``text`` (dependency-free)."""
    from bintu.common.fetch import compute_approx_tokens

    return compute_approx_tokens(text)


@dataclass(frozen=True)
class ContextResult:
    mode: ContextMode
    text: str
    approx_tokens: int
    html_tokens: int
    token_method: str
    limiting_factor: str
    # Deprecated alias for approx_tokens, kept for one release so existing
    # clients reading `tokens` do not break (Phase 1b, item 3).
    tokens: int = 0
    chunk_count: int = 0
    cache_hit: bool = False
    cache_layer: Literal["none", "memory", "persistent"] = "none"
    revalidated: bool = False
    chunks: list[dict[str, Any]] | None = None
    source_url: str = ""
    extracted_at: str = ""
    tokens_saved_estimate: int = 0
    truncated: bool = False
    deduplicated_count: int = 0
    low_yield: bool = False
    yield_hint: str | None = None
    split: bool = False
    # Provenance (added in Phase D): additive for both REST and MCP surfaces.
    request_id: str | None = None
    fetched_at: str | None = None
    requested_url: str | None = None
    final_url: str | None = None
    content_type: str | None = None
    status: int | None = None
    redirect_count: int | None = None
    bytes_fetched: int | None = None
    content_sha256: str | None = None
    cache: CacheInfo | None = None
    extractor_version: str | None = None
    selected_sections: list[dict[str, Any]] | None = None
    canonical_url: str | None = None
    language: str | None = None
    page_title: str | None = None
    page_title_source: str = "none"
    content_fingerprint: str | None = None
    requested_sections: list[str] | None = None
    unmatched_sections: list[str] | None = None
    available_sections: list[str] | None = None
    filtered: bool = False
    section_match_status: str = "not_filtered"
    warnings: list[str] | None = None
    content_cleaning: dict[str, Any] | None = None
    content_quality: ContentQualityAssessment | None = None
    chunk_selection_policy: str = "all"
    selected_chunk_count: int = 0
    omitted_chunk_count: int = 0
    omitted_sections: list[str] | None = None
    usage: dict[str, Any] | None = None
    telemetry: dict[str, Any] | None = None


@dataclass(frozen=True)
class CacheEconomics:
    """Extraction economics preserved across persistent-cache hits."""

    html_tokens: int
    tokens_saved_estimate: int
    limiting_factor: str
    truncated: bool
    extracted_at: str
    page_title: str | None = None
    page_title_source: str = "none"


def _decode_source_text(document: FetchedHTML) -> str:
    """Decode a fetched body for the savings baseline (best effort, no throws).

    The baseline deliberately counts the raw document â€" markup included â€" so
    `tokens_saved_estimate` is approximately "fetched HTML tokens minus
    delivered text tokens", the all-in number the cost-reduction story needs.
    """
    try:
        resolved_encoding = resolve_html_encoding(document.body, document.charset)
        return document.body.decode(resolved_encoding, errors="replace")
    except Exception:  # pragma: no cover - decoder lookup is already guarded
        return ""


def decode_source_text(document: FetchedHTML) -> str:
    """Public alias for the established source-text decoder."""
    return _decode_source_text(document)


def _sentences(text: str) -> list[str]:
    """Split prose into sentences while preserving terminal punctuation."""
    sentence_pattern = re.compile(
        r"""
        (?P<sentence>
            [^.!?]+            # sentence body
            [.!?]+             # terminal punctuation
            ["')\]]*           # optional closing quotes/brackets
        )
        (?P<space>\s+|$)
        """,
        re.VERBOSE,
    )

    sentences: list[str] = []
    position = 0

    for match in sentence_pattern.finditer(text):
        if match.start() > position:
            remainder = text[position : match.start()].strip()
            if remainder:
                sentences.append(remainder)
        sentences.append(match.group("sentence").strip())
        position = match.end()

    if position < len(text):
        remainder = text[position:].strip()
        if remainder:
            sentences.append(remainder)

    return [sentence for sentence in sentences if sentence]


def _is_table_block(block: str) -> bool:
    """Recognize pipe-delimited tables, with or without outer pipes."""
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    return len(lines) >= 2 and all("|" in line for line in lines)


def _retain_referenced_footnotes(selected_text: str, raw_text: str) -> str:
    """Retain footnote entries referenced by a selected section.

    Prefer the extractor-generated ``## Links`` section: its numbered entries
    correspond to the ``[n]`` markers inserted during footnote extraction.
    Fall back to ``## References`` only when no Links section exists.
    """
    referenced = set(re.findall(r"\[(\d+)\]", selected_text))
    if not referenced:
        return selected_text

    links_match = re.search(
        r"(?ms)^## Links\s*$\n(?P<entries>.*?)(?=^## |\Z)",
        raw_text,
    )
    if links_match:
        section_title = "Links"
    else:
        links_match = re.search(
            r"(?ms)^## References\s*$\n(?P<entries>.*?)(?=^## |\Z)",
            raw_text,
        )
        if not links_match:
            return selected_text
        section_title = "References"

    entries: dict[str, list[str]] = {}
    current_number: str | None = None

    for line in links_match.group("entries").splitlines():
        number_match = re.match(r"^\s*(\d+)\.", line)
        if number_match:
            current_number = number_match.group(1)
            entries[current_number] = [line.strip()]
        elif current_number is not None:
            entries[current_number].append(line.strip())

    retained: list[str] = []
    for number in sorted(referenced, key=int):
        entry_lines = entries.get(number)
        if not entry_lines:
            continue
        retained.append("\n".join(line for line in entry_lines if line))

    if not retained:
        return selected_text

    return f"{selected_text.rstrip()}\n\n## {section_title}\n" + "\n\n".join(retained)


def _count_markdown_sections(text: str) -> tuple[int, int]:
    """Count Markdown headings and those followed by nonempty content."""
    lines = text.splitlines()
    headings = [index for index, line in enumerate(lines) if re.match(r"^#{1,6}\s+\S", line.strip())]

    if not headings:
        return 0, 0

    complete = 0
    for position, heading_index in enumerate(headings):
        end = headings[position + 1] if position + 1 < len(headings) else len(lines)
        if "\n".join(lines[heading_index + 1 : end]).strip():
            complete += 1

    return len(headings), complete


async def extract_context(
    request: Request,
    url: str,
    mode: ContextMode = "scrape",
    max_tokens: int = 6000,
    sections: str | None = None,
    selected_sections: list[dict[str, Any]] | None = None,
    cache: bool = True,
    persist: bool = True,
    render_js: bool = False,
    links: str = "inline",
    include_nav: bool = False,
    include_header: bool = False,
    include_footer: bool = False,
    identity: str | None = None,
    raw_text: str | None = None,
    content_truncated: bool = False,
    html_source_text: str | None = None,
    cache_hit: bool = False,
    cache_layer: str = "none",
    document: FetchedHTML | None = None,
    settings: Settings | None = None,
    cache_economics: CacheEconomics | None = None,
    extracted_at: str | None = None,
    content_cleaning: dict[str, Any] | None = None,
    chunk_strategy: Literal["sequential", "semantic"] = "sequential",
    overlap_tokens: int = 0,
    return_metadata: bool = True,
    include_heading_path: bool = True,
    include_page_context: bool = True,
    chunk_selection_policy: Literal["all", "first"] = "all",
    compact_chunks: bool = False,
) -> ContextResult:
    """Fetch, extract, and transform a page into a context-ready document.


    Reuses the existing fetch â†' extract â†' cache pipeline from
    ``bintu.api.routes.extract._scrape_text`` (rate limiting, SSRF guards, 1 MiB cap,
    Supabase + memory cache all intact), then applies the requested mode.
    """
    if settings is None:
        settings = request.app.state.settings
    if identity is None:
        identity = rate_limit_identity(request, settings)

    # Canonicalize pitch-name aliases up front so downstream logic always
    # operates on canonical values. The caller supplies the extraction inputs;
    # this function must not overwrite them.
    mode = normalize_mode(mode)  # type: ignore[assignment]
    if mode not in ("scrape", "chunk", "summarize"):
        raise ValueError(f"Unknown context mode: {mode}")

    raw_text = raw_text or ""
    html_source_text = html_source_text or ""

    resolved_page_title = document.page_title if isinstance(document, FetchedHTML) else None
    resolved_page_title_source = document.page_title_source if isinstance(document, FetchedHTML) else "none"
    if resolved_page_title is None and cache_economics is not None:
        resolved_page_title = cache_economics.page_title
        resolved_page_title_source = cache_economics.page_title_source

    # Preserve the original extraction economics when serving from a
    # persistent cache. Without this, a cache hit would incorrectly report
    # html_tokens=0 and tokens_saved_estimate=0 because the original HTML
    # is no longer available.
    if cache_hit and cache_economics is not None:
        html_tokens = cache_economics.html_tokens
        resolved_extracted_at = cache_economics.extracted_at
    else:
        html_tokens = count_tokens(html_source_text)
        tokens_saved_estimate = None
        resolved_extracted_at = extracted_at or (datetime.now(UTC).isoformat() if cache_layer == "none" else "")

    # Cache lookup observability (Phase 4): measure hit/miss distribution and
    # persistent-cache freshness without logging the raw target URL.
    cache_age_seconds: int | None = None
    if cache_hit and resolved_extracted_at:
        try:
            extracted_time = datetime.fromisoformat(resolved_extracted_at.replace("Z", "+00:00"))
            # Naive timestamps (no timezone) yield null
            if extracted_time.tzinfo is None:
                cache_age_seconds = None
            else:
                age = (datetime.now(UTC) - extracted_time).total_seconds()
                # Future timestamps yield 0; otherwise truncate to integer seconds
                cache_age_seconds = 0 if age < 0 else int(age)
        except (ValueError, TypeError):
            # Missing, empty, or malformed timestamps yield null
            cache_age_seconds = None

    context_request_id: str | None = getattr(
        getattr(request, "state", None),
        "request_id",
        None,
    )
    context_trace_id: str | None = get_or_create_trace_id(context_request_id) if context_request_id else None

    log_cache_lookup_completed(
        request_id=context_request_id,
        url=url,
        cache_hit=cache_hit,
        cache_layer=cache_layer,
        age_seconds=cache_age_seconds,
    )

    # --- Extraction quality normalization ---------------------------------

    deduplicated_count = 0
    token_truncated = False
    scrape_baseline_tokens = 0

    pre_cleaning_text = raw_text
    raw_text = strip_noise_lines(raw_text)
    raw_text = normalize_markdown(raw_text)
    raw_text, deduplicated_count = dedupe_blocks(raw_text)
    raw_text, boilerplate_lines_removed = suppress_boilerplate_lines(raw_text)
    raw_text, _empty_structure_removed = drop_empty_structure(raw_text)

    if content_cleaning is None:
        content_cleaning = {}

    content_cleaning = {
        **content_cleaning,
        "boilerplate_lines_removed": boilerplate_lines_removed,
    }

    assessment = assess_yield(
        count_tokens(raw_text),
        html_tokens,
        html_source_text,
    )

    # --- Mode transformation -----------------------------------------------
    raw_tokens = count_tokens(raw_text)
    split = False
    limiting_factor = "char_cap" if content_truncated else "none"

    transformation_truncated = False
    omitted_chunks: list[dict[str, Any]] = []
    selected_chunks: list[dict[str, Any]] = []
    selected_sections = None
    requested_sections = None
    unmatched_sections = None
    available_sections = None
    filtered = False
    section_match_status = "not_filtered"
    section_warnings = None

    section_selection = None
    if sections:
        section_started = time.perf_counter()
        try:
            # Scrape clips the combined selection to max_tokens. Chunk and
            # summarize must receive the complete selected sections so that
            # chunking and summarizing can apply their own budgets afterward.
            selection_budget = max_tokens if mode == "scrape" else None
            section_selection = select_sections(
                raw_text,
                sections,
                selection_budget,
            )
            selected_sections = section_selection.sections
            requested_sections = list(section_selection.requested_sections)
            unmatched_sections = list(section_selection.unmatched_sections)
            available_sections = list(section_selection.available_sections)
            filtered = section_selection.filtered
            section_match_status = section_selection.match_status
            section_warnings = list(section_selection.warnings)
        except Exception:
            if context_request_id:
                record_stage_trace(
                    request_id=context_request_id,
                    trace_id=context_trace_id,
                    stage="section_selection",
                    status="error",
                    duration_ms=(time.perf_counter() - section_started) * 1000.0,
                    cache_layer=cache_layer,
                )
            raise
        if context_request_id:
            record_stage_trace(
                request_id=context_request_id,
                trace_id=context_trace_id,
                stage="section_selection",
                status="success",
                duration_ms=(time.perf_counter() - section_started) * 1000.0,
                cache_layer=cache_layer,
                tokens_returned=count_tokens(section_selection.text),
            )

    assembly_started = time.perf_counter()
    try:
        if mode == "scrape":
            if section_selection is not None:
                final_text = _retain_referenced_footnotes(
                    section_selection.text,
                    raw_text,
                )
                chunks = []
                token_truncated = section_selection.truncated
                scrape_baseline_tokens = count_tokens(raw_text)
                approx_tokens = count_tokens(final_text)
                transformation_truncated = content_truncated or section_selection.truncated

                if section_selection.truncated:
                    limiting_factor = "token_budget"
            else:
                final_text, token_truncated = truncate_to_token_budget(
                    raw_text,
                    max_tokens,
                )
                chunks = []
                scrape_baseline_tokens = count_tokens(raw_text)
                approx_tokens = count_tokens(final_text)
                transformation_truncated = content_truncated or token_truncated

                if token_truncated:
                    limiting_factor = "token_budget"

        elif mode == "chunk":
            source_text = section_selection.text if section_selection is not None else raw_text
            policy_text = apply_link_policy(
                source_text,
                links=links,
                base_url=url,
            )
            if chunk_strategy == "semantic":
                semantic_chunks = split_semantic_chunks(
                    policy_text,
                    max_tokens=max_tokens,
                    overlap_tokens=overlap_tokens,
                    source_url=sanitize_url(url),
                    content_sha256=hashlib.sha256(policy_text.encode("utf-8")).hexdigest(),
                    extracted_at=resolved_extracted_at,
                )
                chunks = annotate_chunk_locations(
                    [asdict(chunk) for chunk in semantic_chunks],
                    source_text=policy_text,
                )
                chunk_strings = [chunk.text for chunk in semantic_chunks]
            else:
                chunk_strings = split_into_chunks(policy_text, max_tokens)
                chunks = [
                    {
                        "index": index,
                        "text": chunk,
                        "approx_tokens": count_tokens(chunk),
                        "tokens": count_tokens(chunk),
                    }
                    for index, chunk in enumerate(chunk_strings)
                ]
                chunks = annotate_chunk_locations(
                    chunks,
                    source_text=policy_text,
                )

            selected_chunks, omitted_chunks = select_chunks_for_budget(
                chunks,
                max_tokens=max_tokens,
                policy=chunk_selection_policy,
            )
            chunks = selected_chunks
            chunk_strings = [chunk["text"] for chunk in chunks]

            final_text = "\n\n---\n\n".join(chunk_strings) if chunk_strings else ""
            approx_tokens = count_tokens(final_text) if final_text else 0
            split = len(chunk_strings) > 1
            transformation_truncated = content_truncated or bool(omitted_chunks)
            if omitted_chunks:
                limiting_factor = "token_budget"

        elif mode == "summarize":
            if section_selection is not None and not section_selection.sections:
                final_text = ""
                was_truncated = False
                chunks = []
            else:
                source_text = section_selection.text if section_selection is not None else raw_text
                summary_source = summary_text_from_payload(
                    (content_cleaning or {}).get("extractive_summary")
                )
                final_text, was_truncated = summarize_text(
                    summary_source or source_text, max_tokens
                )
                chunks = [
                    {
                        "index": 0,
                        "text": final_text,
                        "approx_tokens": count_tokens(final_text),
                        "tokens": count_tokens(final_text),
                    }
                ]
            approx_tokens = count_tokens(final_text)
            transformation_truncated = content_truncated or was_truncated
            if was_truncated:
                limiting_factor = "token_budget"
        else:
            raise ValueError(f"Unknown context mode: {mode}")

        if mode == "chunk" and chunks:
            chunk_provenance = {
                "page_title": resolved_page_title,
                "page_title_source": resolved_page_title_source,
                "content_fingerprint": compute_content_fingerprint(policy_text),
                "source_url": sanitize_url(url),
                "final_url": (
                    document.final_url
                    if document is not None and isinstance(document, FetchedHTML) and document.final_url
                    else sanitize_url(url)
                ),
                "content_sha256": hashlib.sha256(policy_text.encode("utf-8")).hexdigest(),
                "extracted_at": resolved_extracted_at,
            }
            chunks = attach_chunk_provenance(
                chunks,
                **chunk_provenance,
                max_tokens=max_tokens,
                overlap_tokens=overlap_tokens,
            )

            if include_page_context:
                for chunk in chunks:
                    heading_path = chunk.get("heading_path") or []
                    context_parts = []
                    if resolved_page_title:
                        context_parts.append(f"Page: {resolved_page_title}")
                    if heading_path:
                        context_parts.append("Section: " + " > ".join(heading_path))
                    chunk["page_context"] = (
                        " | ".join(context_parts) if context_parts else "No additional page context available."
                    )

            if not include_heading_path:
                for chunk in chunks:
                    chunk.pop("heading_path", None)

            if not include_page_context:
                for chunk in chunks:
                    chunk.pop("page_context", None)

            if not return_metadata:
                optional_metadata_keys = (
                    "heading_path",
                    "page_context",
                    "contains_code",
                    "contains_table",
                    "contains_links",
                    "link_count",
                    "page_title",
                    "content_fingerprint",
                )
                for chunk in chunks:
                    for key in optional_metadata_keys:
                        chunk.pop(key, None)

            if compact_chunks:
                compact_stripped_keys = (
                    "source_url",
                    "final_url",
                    "content_sha256",
                    "chunk_sha256",
                    "content_fingerprint",
                    "extracted_at",
                    "page_title",
                    "page_title_source",
                    "page_context",
                    "section_index",
                    "chunk_strategy",
                    "contains_code",
                    "contains_table",
                    "contains_links",
                    "link_count",
                )
                for chunk in chunks:
                    for key in compact_stripped_keys:
                        chunk.pop(key, None)

        elif mode == "summarize" and chunks:
            summary_text = final_text or ""
            summary_provenance = {
                "page_title": resolved_page_title,
                "page_title_source": resolved_page_title_source,
                "content_fingerprint": compute_content_fingerprint(summary_text),
                "source_url": sanitize_url(url),
                "final_url": (
                    document.final_url
                    if document is not None and isinstance(document, FetchedHTML) and document.final_url
                    else sanitize_url(url)
                ),
                "content_sha256": hashlib.sha256(summary_text.encode("utf-8")).hexdigest(),
                "extracted_at": resolved_extracted_at,
            }
            chunks = attach_chunk_provenance(
                chunks,
                **summary_provenance,
            )

        tokens_saved_estimate = delivered_savings(
            html_tokens,
            approx_tokens,
        )

        record_cache_tokens_saved(
            mode=mode,
            cache_hit=cache_hit,
            cache_layer=cache_layer,
            approx_tokens=approx_tokens,
            tokens_saved_estimate=tokens_saved_estimate,
        )
    except Exception:
        if context_request_id:
            record_stage_trace(
                request_id=context_request_id,
                trace_id=context_trace_id,
                stage="context_assembly",
                status="error",
                duration_ms=(time.perf_counter() - assembly_started) * 1000.0,
                cache_layer=cache_layer,
            )
        raise

    if context_request_id:
        record_stage_trace(
            request_id=context_request_id,
            trace_id=context_trace_id,
            stage="context_assembly",
            status="success",
            duration_ms=(time.perf_counter() - assembly_started) * 1000.0,
            cache_layer=cache_layer,
            tokens_returned=approx_tokens,
        )

    # Cache economics preserve upstream extraction facts, but they must not
    # erase a mode-specific transformation result. In particular, a cached
    # page served through summarize with a smaller max_tokens budget must
    # still report that this request truncated the content.
    if cache_hit and cache_economics is not None:
        resolved_truncated = cache_economics.truncated or transformation_truncated
        resolved_limiting_factor = cache_economics.limiting_factor
        if limiting_factor != "none":
            resolved_limiting_factor = limiting_factor
    else:
        resolved_truncated = transformation_truncated
        resolved_limiting_factor = limiting_factor

    section_count, complete_section_count = _count_markdown_sections(final_text)
    quality_assessment = assess_content_quality(
        extracted_characters=len(final_text),
        boilerplate_characters=detect_boilerplate_characters(final_text),
        pre_cleaning_characters=len(pre_cleaning_text),
        total_sections=section_count,
        complete_sections=complete_section_count,
    )
    quality_assessment = evaluate_content_quality_policy(
        quality_assessment,
        policy=getattr(settings, "quality_policy", "observe"),
        url=url,
    )

    # Stage 11 & 12: Usage metering and telemetry
    from bintu.metering.billing import classify_usage

    billing = classify_usage(
        tokens=approx_tokens,
        mode=mode,
        cache_hit=cache_hit,
        extraction_failed=False,
        quality_rejected=quality_assessment.policy == "enforce"
        and quality_assessment.score < getattr(settings, "quality_minimum_score", 0.0),
    )
    usage_payload = {
        "billable_units": billing.billable_units,
        "unit": billing.unit,
        "cache_credit_applied": billing.cache_credit_applied,
        "estimated_cost_usd": billing.estimated_cost_usd,
    }
    telemetry_payload = {
        "request_id": getattr(getattr(request, "state", None), "request_id", None),
        "extractor_version": getattr(settings, "service_version", "1.4.0"),
        "quality_score": quality_assessment.score,
        "tokens_returned": approx_tokens,
    }

    return ContextResult(
        mode=mode,
        chunk_selection_policy=chunk_selection_policy,
        selected_chunk_count=len(selected_chunks),
        omitted_chunk_count=len(omitted_chunks),
        omitted_sections=omitted_sections(omitted_chunks),
        text=final_text,
        approx_tokens=approx_tokens,
        html_tokens=html_tokens,
        token_method=TOKEN_METHOD,
        deduplicated_count=deduplicated_count,
        low_yield=assessment.low_yield,
        yield_hint=assessment.hint,
        limiting_factor=resolved_limiting_factor,
        tokens=approx_tokens,
        chunk_count=len(chunks),
        cache_hit=cache_hit,
        cache_layer=cache_layer,
        chunks=chunks,
        source_url=url,
        extracted_at=resolved_extracted_at,
        tokens_saved_estimate=tokens_saved_estimate,
        truncated=resolved_truncated,
        split=split,
        request_id=getattr(
            getattr(request, "state", None),
            "request_id",
            None,
        ),
        fetched_at=None,
        requested_url=None,
        final_url=None,
        content_type=None,
        status=document.status if not cache_hit and isinstance(document, FetchedHTML) else None,
        redirect_count=document.redirect_count if not cache_hit and isinstance(document, FetchedHTML) else None,
        bytes_fetched=None,
        content_sha256=None,
        cache=None,
        extractor_version=None,
        selected_sections=selected_sections,
        canonical_url=document.canonical_url if not cache_hit and isinstance(document, FetchedHTML) else None,
        language=document.language if not cache_hit and isinstance(document, FetchedHTML) else None,
        page_title=resolved_page_title,
        page_title_source=resolved_page_title_source,
        content_fingerprint=compute_content_fingerprint(policy_text) if mode == "chunk" else None,
        requested_sections=requested_sections,
        unmatched_sections=unmatched_sections,
        available_sections=available_sections,
        filtered=filtered,
        section_match_status=section_match_status,
        warnings=section_warnings,
        content_cleaning=content_cleaning,
        content_quality=quality_assessment,
        usage=usage_payload,
        telemetry=telemetry_payload,
    )


def attach_chunk_provenance(
    chunks: list[dict[str, Any]],
    *,
    source_url: str,
    final_url: str | None,
    content_sha256: str | None,
    extracted_at: str,
    page_title: str | None = None,
    page_title_source: str = "none",
    content_fingerprint: str | None = None,
    max_tokens: int | None = None,
    overlap_tokens: int | None = None,
) -> list[dict[str, Any]]:
    """Attach source provenance and stable retrieval identity to chunks."""
    provenance = {
        "source_url": sanitize_url(source_url),
        "final_url": final_url,
        "content_sha256": content_sha256,
        "extracted_at": extracted_at,
        "page_title": page_title,
        "page_title_source": page_title_source,
        "content_fingerprint": content_fingerprint,
    }
    enriched: list[dict[str, Any]] = []

    for chunk in chunks:
        chunk_text = str(chunk.get("text", ""))
        chunk_digest = hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()
        occurrence = sum(1 for prev in enriched if prev["chunk_sha256"] == chunk_digest)
        chunk_id = chunk.get("chunk_id") or make_chunk_id(
            source_url=sanitize_url(source_url),
            content_sha256=chunk_digest,
            chunk_strategy="sequential",
            occurrence=occurrence,
            max_tokens=max_tokens,
            overlap_tokens=overlap_tokens,
        )
        enriched.append(
            {
                **chunk,
                **provenance,
                "content_sha256": content_sha256,
                "chunk_id": chunk_id,
                "chunk_sha256": chunk_digest,
            }
        )

    return enriched


def delivered_savings(html_tokens: int, approx_tokens: int) -> int:
    """Return the non-negative token savings estimate for a delivered response."""
    return max(0, html_tokens - approx_tokens)
