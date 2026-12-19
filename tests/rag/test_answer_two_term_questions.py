import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk


class _FakeRepository:
    def __init__(self, chunks):
        self._chunks = chunks

    async def search_chunks(
        self, *, query, limit, access_labels, owner_identity, document_id=None
    ):
        return list(self._chunks)


def _chunk(chunk_id, text, heading):
    return RetrievedChunk(
        chunk_id=chunk_id,
        revision_id="revision-1",
        document_id="doc-1",
        text=text,
        score=1.0,
        source_url="https://example.test/doc",
        final_url="https://example.test/doc",
        heading_path=heading,
        access_labels=("public",),
    )


class TwoTermQuestionTests(unittest.IsolatedAsyncioTestCase):
    async def _answer(self, query, chunk):
        service = RagAnswerService(RagRetrievalService(_FakeRepository([chunk])))
        return await service.answer(
            query=query, limit=5, access_labels=("public",), owner_identity=None
        )

    async def test_who_created_python_abstains_on_unrelated_python_sentence(self):
        chunk = _chunk(
            "c-python",
            "Let's try some simple Python commands.",
            ("Tutorial", "Getting started"),
        )
        result = await self._answer("Who created Python?", chunk)
        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(len(result.citations), 0)

    async def test_who_is_the_mayor_of_banjul_still_answers(self):
        chunk = _chunk(
            "c-banjul",
            "Mayor | Rohey Malick Lowe\nPopulation | 31,301",
            ("Banjul",),
        )
        result = await self._answer("Who is the mayor of Banjul?", chunk)
        self.assertFalse(result.insufficient_evidence)
        self.assertIn("Rohey Malick Lowe", result.answer)


if __name__ == "__main__":
    unittest.main()
