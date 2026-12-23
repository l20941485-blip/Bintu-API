"""Chunk locations from /scrape/chunks are exact or explicitly null, never guessed."""

from __future__ import annotations

import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from bintu.scraper.fetcher import FetchedHTML
from bintu.settings import Settings
from main import create_app

URL = "https://example.com/chunk-offsets"
SENTENCES = " ".join(
    f"Sentence number {i} explains part {i} of the topic in detail." for i in range(60)
)
HTML = (
    "<html><body><main><h1>Guide</h1>"
    "<p>Short intro paragraph for the page.</p>"
    f"<h2>Long</h2><p>{SENTENCES}</p></main></body></html>"
).encode()


class ChunkLocationTests(unittest.TestCase):
    def _chunks(self, strategy: str, overlap: int = 0) -> list[dict]:
        document = FetchedHTML(final_url=URL, body=HTML, charset="utf-8")
        with (
            patch("bintu.api.scrape_adapter._enforce_robots", new=AsyncMock(return_value=None)),
            patch("bintu.api.scrape_adapter.fetch_html_document", return_value=document),
        ):
            client = TestClient(create_app(Settings(api_key="", render_js_enabled=False, require_auth=False)))
            response = client.post(
                "/api/v1/scrape/chunks",
                params={
                    "max_tokens": 100,
                    "chunk_strategy": strategy,
                    "overlap_tokens": overlap,
                },
                json={"url": URL},
            )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["chunks"]

    def _assert_exact_or_null(self, chunks: list[dict]) -> None:
        previous_end = 0
        for chunk in chunks:
            start, end = chunk.get("char_start"), chunk.get("char_end")
            if chunk["reassembled"]:
                self.assertIsNone(start)
                self.assertIsNone(end)
                continue
            self.assertFalse(chunk["reassembled"])
            self.assertEqual(end - start, len(chunk["text"]))
            self.assertGreaterEqual(start, previous_end)
            previous_end = end

    def test_semantic_offsets_are_exact_or_null(self) -> None:
        chunks = self._chunks("semantic")
        self.assertGreater(len(chunks), 2)
        self._assert_exact_or_null(chunks)
        self.assertTrue(any(c.get("char_start") is not None for c in chunks))

    def test_semantic_offsets_with_overlap_are_exact_or_null(self) -> None:
        self._assert_exact_or_null(self._chunks("semantic", overlap=20))

    def test_sequential_offsets_are_exact_or_null(self) -> None:
        self._assert_exact_or_null(self._chunks("sequential"))
