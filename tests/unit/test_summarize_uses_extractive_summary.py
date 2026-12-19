"""summarize mode returns the extractive summary sentences when one is supplied."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

from bintu.extraction.context import CacheEconomics, extract_context

RAW_TEXT = (
    "Alpha defines the thing. Beta explains usage. "
    "Gamma is a ferry timetable line. Delta closes the page."
)
SUMMARY_SENTENCES = ["Alpha defines the thing.", "Beta explains usage."]


def _request() -> SimpleNamespace:
    return SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(settings=SimpleNamespace())),
        state=SimpleNamespace(request_id="test-request"),
    )


def _economics() -> CacheEconomics:
    return CacheEconomics(
        html_tokens=1000,
        tokens_saved_estimate=0,
        limiting_factor="none",
        truncated=False,
        extracted_at=datetime.now(UTC).isoformat(),
    )


def _cleaning(with_summary: bool) -> dict:
    cleaning: dict = {"applied": False, "strategy": "standard"}
    if with_summary:
        cleaning["extractive_summary"] = {
            "applied": True,
            "mode": "key_sentences",
            "requested_sentence_count": 2,
            "returned_sentence_count": 2,
            "truncated": False,
            "sentences": [
                {
                    "text": text,
                    "heading_path": [],
                    "char_start": RAW_TEXT.index(text),
                    "char_end": RAW_TEXT.index(text) + len(text),
                    "score": 1.0,
                }
                for text in SUMMARY_SENTENCES
            ],
        }
    return cleaning


def _summarize(with_summary: bool, max_tokens: int = 100):
    return asyncio.run(
        extract_context(
            request=_request(),
            url="https://example.com/article",
            mode="summarize",
            max_tokens=max_tokens,
            cache=True,
            identity="test-identity",
            raw_text=RAW_TEXT,
            html_source_text="<html><body>Original HTML</body></html>",
            cache_hit=True,
            cache_layer="persistent",
            cache_economics=_economics(),
            content_cleaning=_cleaning(with_summary),
        )
    )


def _chunk_text(result) -> str:
    chunk = result.chunks[0]
    return chunk["text"] if isinstance(chunk, dict) else chunk.text


def test_summarize_returns_the_extractive_summary_sentences() -> None:
    result = _summarize(with_summary=True)

    assert _chunk_text(result) == "\n\n".join(SUMMARY_SENTENCES)
    assert "ferry" not in _chunk_text(result)


def test_summarize_without_a_summary_keeps_the_leading_behavior() -> None:
    result = _summarize(with_summary=False)

    assert _chunk_text(result).startswith("Alpha defines the thing.")
    assert "ferry" in _chunk_text(result)
