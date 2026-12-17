import asyncio
import unittest
from unittest.mock import Mock

from bintu.rag.answer import RagAnswerService, RetrievedChunk

TEXT = "Alpha beta.\n\nUse an API key to authenticate.\n\nOmega."
QUOTE = "Use an API key to authenticate."


def make_chunk(char_start, char_end):
    return RetrievedChunk(
        chunk_id="chunk-1",
        revision_id="revision-1",
        document_id="document-1",
        text=TEXT,
        score=1.0,
        source_url="https://docs.example.com/auth",
        final_url="https://docs.example.com/auth",
        heading_path=("Docs", "Auth"),
        access_labels=("docs",),
        char_start=char_start,
        char_end=char_end,
        quote=QUOTE,
        citation_origin="chunk_evidence",
    )


def cite(chunk):
    service = RagAnswerService(Mock())
    return asyncio.run(service._to_citation(chunk, access_context=object()))


class ChunkEvidenceOffsetTests(unittest.TestCase):
    def test_offsets_point_at_quote_inside_source(self):
        citation = cite(make_chunk(100, 100 + len(TEXT)))
        expected = 100 + TEXT.index(QUOTE)
        self.assertEqual(citation.char_start, expected)
        self.assertEqual(citation.char_end, expected + len(QUOTE))
        self.assertEqual(citation.citation_origin, "chunk_evidence")

    def test_length_mismatch_returns_no_offsets(self):
        citation = cite(make_chunk(100, 100 + len(TEXT) + 5))
        self.assertIsNone(citation.char_start)
        self.assertIsNone(citation.char_end)

    def test_missing_chunk_offsets_return_no_offsets(self):
        citation = cite(make_chunk(None, None))
        self.assertIsNone(citation.char_start)
        self.assertIsNone(citation.char_end)


if __name__ == "__main__":
    unittest.main()
