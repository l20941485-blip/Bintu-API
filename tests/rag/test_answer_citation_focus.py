import unittest
from types import SimpleNamespace
from unittest.mock import patch

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk


class FakeAnswerRepository:
    def __init__(self, chunks):
        self._chunks = chunks

    async def search_chunks(self, *, query, limit, access_labels, owner_identity, document_id=None):
        return self._chunks[:limit]


def make_chunk(chunk_id, text):
    return RetrievedChunk(
        chunk_id=chunk_id,
        revision_id="revision-1",
        document_id="document-1",
        text=text,
        score=1.0,
        source_url="https://example.com/original",
        final_url="https://example.com/final",
        heading_path=("Guide", "Authentication"),
        access_labels=("public",),
        char_start=None,
        char_end=None,
        quote="",
        citation_origin="chunk_evidence",
    )


TEXT = (
    "Invoices are issued monthly by the billing team. "
    "Use an API key to authenticate every request. "
    "Rate limits reset at midnight for all plans."
)


def build_service():
    repository = FakeAnswerRepository([make_chunk("chunk-auth", TEXT)])
    return RagAnswerService(RagRetrievalService(repository))


class CitationFocusTests(unittest.IsolatedAsyncioTestCase):
    async def test_quote_is_focused_on_selected_statement(self):
        result = await build_service().answer(query="How do I authenticate?")

        self.assertFalse(result.insufficient_evidence)
        self.assertEqual(len(result.citations), 1)
        quote = result.citations[0].quote
        self.assertIn(quote, TEXT)
        self.assertLess(len(quote), len(TEXT))
        self.assertEqual(quote, result.answer.strip())

    async def test_abstains_when_no_citation_verifies(self):
        failed = SimpleNamespace(
            verified_quote=None,
            citation_origin="chunk_evidence",
            exact_source_span=False,
            status="quote_not_found",
        )
        with patch("bintu.rag.answer.verify_citation", return_value=failed):
            result = await build_service().answer(query="How do I authenticate?")

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.abstention_reason, "no_verified_citation")
        self.assertEqual(result.answer, "")
        self.assertEqual(result.citations, ())

    async def test_body_match_beats_heading_only_match(self):
        result = await build_service().answer(query="How do I authenticate?")

        self.assertIn("API key", result.answer)
        self.assertNotIn("Invoices", result.answer)
