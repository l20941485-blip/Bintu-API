"""Extraction response shaping for REST and MCP surfaces.

This module centralizes the final envelope construction used after extraction,
without changing the underlying behavior or cache semantics. It preserves the
existing public JSON shape while making it easy to validate and test the
response contract in one place.
"""

from __future__ import annotations

import json
from typing import Any

from bintu_api.extraction.context import ContextResult
from bintu_api.security.url_safety import sanitize_url


def build_response_provenance(context: ContextResult) -> dict[str, Any]:
    """Return the additive provenance payload for REST/MCP compatibility."""
    provenance: dict[str, Any] = {}
    if context.request_id is not None:
        provenance["request_id"] = context.request_id
    if context.fetched_at is not None:
        provenance["fetched_at"] = context.fetched_at
    if context.extracted_at is not None:
        provenance["extracted_at"] = context.extracted_at
    if context.requested_url is not None:
        provenance["requested_url"] = context.requested_url
    if context.final_url is not None:
        provenance["final_url"] = context.final_url
    if context.content_type is not None:
        provenance["content_type"] = context.content_type
    if context.status is not None:
        provenance["status"] = context.status
    if context.redirect_count is not None:
        provenance["redirect_count"] = context.redirect_count
    if context.bytes_fetched is not None:
        provenance["bytes_fetched"] = context.bytes_fetched
    if context.content_sha256 is not None:
        provenance["content_sha256"] = context.content_sha256
    if context.cache is not None:
        provenance["cache"] = {
            "hit": context.cache.hit,
            "layer": context.cache.layer,
            "age_seconds": context.cache.age_seconds,
            "ttl_seconds": context.cache.ttl_seconds,
            "fresh": context.cache.fresh,
            "stale_reason": context.cache.stale_reason,
            "revalidated": context.cache.revalidated,
        }
    if context.extractor_version is not None:
        provenance["extractor_version"] = context.extractor_version
    if context.canonical_url is not None:
        provenance["canonical_url"] = context.canonical_url
    if context.language is not None:
        provenance["language"] = context.language
    if context.content_cleaning is not None:
        provenance["content_cleaning"] = context.content_cleaning
    if context.page_title is not None:
        provenance["page_title"] = context.page_title
        provenance["page_title_source"] = context.page_title_source
    return provenance


def _content_quality_payload(
    context: ContextResult,
) -> dict[str, Any] | None:
    """Return the additive content-quality payload."""
    if context.content_quality is None:
        return None

    return {
        "score": context.content_quality.score,
        "boilerplate_ratio": context.content_quality.boilerplate_ratio,
        "main_content_coverage": context.content_quality.main_content_coverage,
        "section_completeness": context.content_quality.section_completeness,
    }


def _mcp_selected_text(context: ContextResult) -> str:
    """Return MCP text with selected-section headings restored."""
    if context.selected_sections is None:
        return context.text
    parts = []
    for section in context.selected_sections:
        level = max(int(section.get("level", 0)), 0)
        heading = str(section.get("heading", ""))
        text = str(section.get("text", ""))
        heading_line = f"{'#' * level} {heading}".strip()
        if heading and text.startswith(heading_line):
            parts.append(text)
        else:
            parts.append(f"{heading_line}\n{text}".strip())
    return "\n\n".join(parts)


def build_mcp_envelope(
    context: ContextResult,
    source_url: str,
    *,
    restore_section_headings: bool = False,
) -> dict[str, Any]:
    """Build the public MCP structured output envelope without altering semantics."""
    provenance = build_response_provenance(context)
    safe_source_url = sanitize_url(source_url)

    envelope: dict[str, Any] = {
        "mode": context.mode,
        "tokens": context.tokens,
        "approx_tokens": context.approx_tokens,
        "html_tokens": context.html_tokens,
        "token_method": context.token_method,
        "limiting_factor": context.limiting_factor,
        "chunk_count": context.chunk_count,
        "cache_hit": context.cache_hit,
        "cache_layer": context.cache_layer,
        "revalidated": context.revalidated,
        "source_url": safe_source_url,
        "extracted_at": context.extracted_at,
        "tokens_saved_estimate": context.tokens_saved_estimate,
        "deduplicated_count": context.deduplicated_count,
        "low_yield": context.low_yield,
        **({"yield_hint": context.yield_hint} if context.low_yield else {}),
        **(
            {"content_quality": _content_quality_payload(context)}
            if context.content_quality is not None
            else {}
        ),
        "text": (
            _mcp_selected_text(context)
            if restore_section_headings
            else context.text
        ),
        "truncated": context.truncated,
        "omitted_sections": context.omitted_sections,
        "chunk_selection_policy": context.chunk_selection_policy,
        **(
            {
                "selected_sections": context.selected_sections,
                "requested_sections": context.requested_sections,
                "unmatched_sections": context.unmatched_sections,
                "available_sections": context.available_sections,
                "filtered": context.filtered,
                "section_match_status": context.section_match_status,
                "warnings": context.warnings,
            }
            if context.selected_sections is not None
            else {}
        ),
        "split": context.split,
        "chunks": context.chunks,
        **provenance,
        **({"usage": context.usage} if context.usage else {}),
        **({"telemetry": context.telemetry} if context.telemetry else {}),
    }

    # Chunk mode already returns the document in `chunks[].text`. Keeping the
    # rejoined document in `text` would duplicate every chunk in the MCP
    # envelope. `content[0].text` still contains the serialized envelope for
    # MCP backward compatibility.
    if context.mode == "chunk":
        envelope["text"] = ""

    return envelope


def build_rest_response(context: ContextResult, source_url: str) -> dict[str, Any]:
    """Build the REST response dict while keeping the existing output shape."""
    provenance = build_response_provenance(context)
    safe_source_url = sanitize_url(source_url)
    return {
        "url": safe_source_url,
        "text": context.text,
        "truncated": context.truncated,
        "omitted_sections": context.omitted_sections,
        "chunk_selection_policy": context.chunk_selection_policy,
        "cache_hit": context.cache_hit,
        "cache_layer": context.cache_layer,
        "revalidated": context.revalidated,
        "approx_tokens": context.approx_tokens,
        "token_method": context.token_method,
        "tokens": context.tokens,
        "tokens_saved_estimate": context.tokens_saved_estimate,
        "low_yield": context.low_yield,
        **({"yield_hint": context.yield_hint} if context.low_yield else {}),
        **(
            {"content_quality": _content_quality_payload(context)}
            if context.content_quality is not None
            else {}
        ),
        **(
            {
                "selected_sections": context.selected_sections,
                "requested_sections": context.requested_sections,
                "unmatched_sections": context.unmatched_sections,
                "available_sections": context.available_sections,
                "filtered": context.filtered,
                "section_match_status": context.section_match_status,
                "warnings": context.warnings,
            }
            if context.selected_sections is not None
            else {}
        ),
        **({"usage": context.usage} if context.usage else {}),
        **({"telemetry": context.telemetry} if context.telemetry else {}),
        "provenance": provenance,
    }


def build_mcp_text_payload(envelope: dict[str, Any]) -> str:
    """Serialize the MCP envelope exactly as the existing endpoint does."""
    return json.dumps(envelope)
