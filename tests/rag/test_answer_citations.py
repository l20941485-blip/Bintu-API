import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk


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
    quote="",
    citation_origin="chunk_evidence",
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
        quote=quote,
        citation_origin=citation_origin,
    )


class FakeSourceRepository:
    def __init__(self, source_text):
        self._source_text = source_text

    async def get_revision_source_text(self, *, access_context, revision_id):
        return self._source_text


class AnswerCitationTests(unittest.IsolatedAsyncioTestCase):
    async def test_citation_uses_verified_exact_source_span(self):
        text = "## Authentication\n\nUse an API key."
        quote = text[19:]
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-auth",
                    text,
                    char_start=19,
                    char_end=len(text),
                    quote=quote,
                    citation_origin="exact_source_span",
                )
            ]
        )
        source_repo = FakeSourceRepository(text)
        service = RagAnswerService(
            RagRetrievalService(repository),
            revision_source_repository=source_repo,
        )

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.char_start, 19)
        self.assertEqual(citation.char_end, len(text))
        self.assertEqual(citation.quote, quote)
        self.assertEqual(citation.citation_origin, "exact_source_span")
        self.assertEqual(citation.verification_status, "verified")
        self.assertIsNone(result.abstention_reason)

    async def test_does_not_cite_a_partial_span_for_a_full_statement(self):
        text = "## Authentication\n\nUse an API key."
        quote = text[20:32]
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-auth",
                    text,
                    char_start=20,
                    char_end=32,
                    quote=quote,
                    citation_origin="exact_source_span",
                )
            ]
        )
        source_repo = FakeSourceRepository(text)
        service = RagAnswerService(
            RagRetrievalService(repository),
            revision_source_repository=source_repo,
        )

        result = await service.answer(query="How do I authenticate?")

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.answer, "")
        self.assertEqual(result.citations, ())

    async def test_citation_uses_chunk_evidence(self):
        text = "Use an API key."
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-auth",
                    text,
                    citation_origin="chunk_evidence",
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.quote, text)
        self.assertEqual(citation.citation_origin, "chunk_evidence")
        self.assertEqual(citation.verification_status, "verified")
        self.assertIsNone(result.abstention_reason)

    async def test_citation_falls_back_to_bounded_excerpt(self):
        text = "Use an API key."
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-auth",
                    text,
                    citation_origin="bounded_excerpt",
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.char_start, 0)
        self.assertEqual(citation.char_end, len(text))
        self.assertEqual(citation.quote, text)
        self.assertEqual(citation.citation_origin, "bounded_excerpt")
        self.assertEqual(citation.verification_status, "verified")
        self.assertIsNone(result.abstention_reason)

    async def test_exact_source_without_source_is_source_unavailable(self):
        text = "Use an API key."
        repository = FakeAnswerRepository([
            make_chunk(
                "chunk-auth",
                text,
                char_start=0,
                char_end=len(text),
                quote=text,
                citation_origin="exact_source_span",
            )
        ])
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.citation_origin, "chunk_evidence")
        self.assertEqual(citation.verification_status, "source_unavailable")
        self.assertIsNotNone(citation.char_start)
        self.assertIsNotNone(citation.char_end)
        self.assertEqual(
            text[citation.char_start : citation.char_end], citation.quote
        )

    async def test_quote_mismatch_is_unverified(self):
        text = "Use an API key."
        repository = FakeAnswerRepository([
            make_chunk(
                "chunk-auth",
                text,
                char_start=0,
                char_end=len(text),
                quote=text,
                citation_origin="exact_source_span",
            )
        ])
        service = RagAnswerService(
            RagRetrievalService(repository),
            revision_source_repository=FakeSourceRepository("Different source text."),
        )

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.citation_origin, "chunk_evidence")
        self.assertEqual(citation.verification_status, "unverified")

    async def test_invalid_offsets_are_unverified(self):
        text = "Use an API key."
        repository = FakeAnswerRepository([
            make_chunk(
                "chunk-auth",
                text,
                char_start=-1,
                char_end=999,
                quote=text,
                citation_origin="exact_source_span",
            )
        ])
        service = RagAnswerService(
            RagRetrievalService(repository),
            revision_source_repository=FakeSourceRepository(text),
        )

        result = await service.answer(query="How do I authenticate?")

        citation = result.citations[0]
        self.assertEqual(citation.citation_origin, "chunk_evidence")
        self.assertEqual(citation.verification_status, "unverified")

    async def test_summary_cites_only_chunks_with_a_supported_statement(self):
        supported_text = "Use an API key."
        partial_text = "Invoices are issued monthly."
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-supported",
                    supported_text,
                    citation_origin="chunk_evidence",
                ),
                make_chunk(
                    "chunk-partial",
                    partial_text,
                    char_start=0,
                    char_end=8,
                    quote=partial_text[:8],
                    citation_origin="exact_source_span",
                ),
                make_chunk("chunk-empty", "", citation_origin="chunk_evidence"),
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="summarize", mode="summary")

        self.assertEqual(
            result.answer,
            "Use an API key. Invoices are issued monthly.",
        )
        self.assertEqual(
            [citation.chunk_id for citation in result.citations],
            ["chunk-supported"],
        )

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
