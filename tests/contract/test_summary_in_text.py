from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from bintu.extraction.cache_store import CachedMarkdown
from bintu.settings import Settings
from main import create_app

API_KEY = "test-summary-text-key"
FIRST = "Bintu extracts clean Markdown for retrieval."
SECOND = "It preserves headings and source context."
THIRD = "Call the extraction endpoint with a public URL."
MARKDOWN = f"# Guide\n\n{FIRST}\n\n{SECOND}\n\n{THIRD}"


def _sentence(text: str) -> dict:
    start = MARKDOWN.index(text)
    return {
        "text": text,
        "heading_path": ["Guide"],
        "char_start": start,
        "char_end": start + len(text),
        "score": 1.0,
    }


def _cached(mode: str, sentences: list[dict]) -> CachedMarkdown:
    cleaning: dict = {
        "applied": True,
        "strategy": "main_content",
        "boilerplate_lines_removed": 0,
        "terminal_sections_removed": 0,
        "deduplicated_count": 0,
    }
    if mode != "none":
        cleaning["extractive_summary"] = {
            "applied": True,
            "mode": mode,
            "requested_sentence_count": 2,
            "returned_sentence_count": len(sentences),
            "truncated": False,
            "sentences": sentences,
        }
    return CachedMarkdown(
        markdown=MARKDOWN,
        truncated=False,
        html_tokens=50,
        tokens_saved_estimate=40,
        limiting_factor="none",
        extracted_at="2026-01-01T00:00:00+00:00",
        content_cleaning=cleaning,
    )


@pytest.fixture()
def client() -> TestClient:
    settings = Settings(api_key=API_KEY, bintu_mcp_api_key="", require_auth=True)
    return TestClient(create_app(settings=settings))


def _get(client: TestClient, mode: str, sentences: list[dict]):
    document = type(
        "FetchedHTML",
        (),
        {
            "body": b"<html><body><p>Example</p></body></html>",
            "final_url": "https://example.com/",
            "charset": "utf-8",
        },
    )()
    with patch(
        "bintu.api.scrape_adapter._fetch_and_extract",
        new=AsyncMock(return_value=(document, _cached(mode, sentences), "none", False)),
    ):
        return client.get(
            "/api/v1/scrape/text",
            params={
                "url": "https://example.com/page",
                "main_content_only": True,
                "summary_mode": mode,
                "summary_sentence_count": 2,
            },
            headers={"X-API-Key": API_KEY},
        )


@pytest.mark.parametrize("mode", ["leading", "key_sentences"])
def test_text_is_the_joined_selected_sentences(client: TestClient, mode: str) -> None:
    response = _get(client, mode, [_sentence(FIRST), _sentence(SECOND)])

    assert response.status_code == 200, response.text
    assert response.json()["text"] == f"{FIRST}\n\n{SECOND}"


def test_mode_none_keeps_the_full_text(client: TestClient) -> None:
    response = _get(client, "none", [])

    assert response.status_code == 200, response.text
    text = response.json()["text"]
    assert FIRST in text and THIRD in text


def test_empty_selection_falls_back_to_the_full_text(client: TestClient) -> None:
    response = _get(client, "leading", [])

    assert response.status_code == 200, response.text
    assert THIRD in response.json()["text"]
