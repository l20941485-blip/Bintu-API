import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk


class FakeAnswerRepository:
    def __init__(self, chunks):
        self._chunks = chunks

    async def search_chunks(
        self, *, query, limit, access_labels, owner_identity, document_id=None
    ):
        return self._chunks[:limit]


class FakeSourceRepository:
    def __init__(self, source_text):
        self._source_text = source_text

    async def get_revision_source_text(self, *, access_context, revision_id):
        return self._source_text


def make_chunk(text, *, char_start, char_end, quote, citation_origin):
    return RetrievedChunk(
        chunk_id="chunk-auth",
        revision_id="revision-1",
        document_id="document-1",
        text=text,
        score=1.0,
        source_url="https://example.com/original",
        final_url="https://example.com/final",
        heading_path=("Guide", "Authentication"),
        access_labels=("public",),
        char_start=char_start,
        char_end=char_end,
        quote=quote,
        citation_origin=citation_origin,
    )


def build_service(chunk, source_text=None):
    source_repo = None if source_text is None else FakeSourceRepository(source_text)
    return RagAnswerService(
        RagRetrievalService(FakeAnswerRepository([chunk])),
        revision_source_repository=source_repo,
    )


DOC = "## Authentication\n\nUse an API key."
BODY = DOC[19:]


class CitationChunkRangeTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_span_matches_source_and_reports_chunk_range(self):
        chunk = make_chunk(
            BODY, char_start=19, char_end=len(DOC), quote=BODY,
            citation_origin="exact_source_span",
        )
        result = await build_service(chunk, DOC).answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.verification_status, "verified")
        self.assertEqual(DOC[citation.char_start : citation.char_end], citation.quote)
        self.assertEqual(citation.chunk_char_start, 19)
        self.assertEqual(citation.chunk_char_end, len(DOC))

    async def test_mismatched_chunk_length_keeps_chunk_range(self):
        chunk = make_chunk(
            BODY, char_start=100, char_end=100 + len(BODY) + 7, quote=BODY,
            citation_origin="chunk_evidence",
        )
        result = await build_service(chunk).answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertIsNone(citation.char_start)
        self.assertIsNone(citation.char_end)
        self.assertEqual(citation.chunk_char_start, 100)
        self.assertEqual(citation.chunk_char_end, 100 + len(BODY) + 7)

    async def test_unavailable_source_keeps_chunk_range(self):
        chunk = make_chunk(
            BODY, char_start=19, char_end=len(DOC), quote=BODY,
            citation_origin="exact_source_span",
        )
        service = RagAnswerService(
            RagRetrievalService(FakeAnswerRepository([chunk])),
            revision_source_repository=FakeSourceRepository(None),
        )
        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.verification_status, "source_unavailable")
        self.assertIsNotNone(citation.char_start)
        self.assertIsNotNone(citation.char_end)
        self.assertEqual(
            DOC[citation.char_start : citation.char_end], citation.quote
        )
        self.assertEqual(citation.chunk_char_start, 19)
        self.assertEqual(citation.chunk_char_end, len(DOC))


if __name__ == "__main__":
    unittest.main()
