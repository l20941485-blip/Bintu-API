import unittest

from bintu_api.rag.answer import RagAnswerService
from bintu_api.rag.retrieval import RagRetrievalService, RetrievedChunk


class FakeAnswerRepository:
    def __init__(self, chunks):
        self._chunks = chunks

    async def search_chunks(
        self,
        *,
        query,
        limit,
        access_labels,
        owner_identity,
        document_id=None,
    ):
        return self._chunks[:limit]


def make_chunk(
    chunk_id,
    text,
    *,
    char_start=None,
    char_end=None,
):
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
        char_start=char_start,
        char_end=char_end,
    )


class AnswerCitationTests(unittest.IsolatedAsyncioTestCase):
    async def test_citation_uses_stored_offsets_and_verbatim_quote(self):
        text = "## Authentication\n\nUse an API key."
        repository = FakeAnswerRepository(
            [make_chunk("chunk-auth", text, char_start=18, char_end=32)]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.char_start, 18)
        self.assertEqual(citation.char_end, 32)
        self.assertEqual(citation.quote, text[18:32])
        self.assertEqual(citation.citation_origin, "stored_offsets")
        self.assertIsNone(result.abstention_reason)

    async def test_citation_falls_back_to_bounded_excerpt(self):
        text = "Use an API key."
        repository = FakeAnswerRepository(
            [make_chunk("chunk-auth", text)]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.char_start, 0)
        self.assertEqual(citation.char_end, len(text))
        self.assertEqual(citation.quote, text)
        self.assertEqual(citation.citation_origin, "bounded_excerpt")
        self.assertEqual(citation.citation_origin, "bounded_excerpt")

    async def test_no_chunks_sets_no_chunks_reason(self):
        service = RagAnswerService(
            RagRetrievalService(FakeAnswerRepository([]))
        )

        result = await service.answer(query="How do I authenticate?")

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.abstention_reason, "no_chunks")
        self.assertEqual(result.citations, ())

    async def test_below_threshold_sets_abstention_reason(self):
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-unrelated",
                    "## Billing\n\nInvoices are issued monthly.",
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="kubernetes ingress tls certificate")

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.abstention_reason, "below_term_threshold")
        self.assertEqual(result.citations, ())


if __name__ == "__main__":
    unittest.main(verbosity=2)
