import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk

MAX_COLLABORATORS = "What is the maximum number of collaborators on a project?"
HOW_MANY_OWNERS = "How many owners can a project have?"


class FakeRepository:
    def __init__(self, chunks):
        self._chunks = chunks

    async def search_chunks(
        self, *, query, limit, access_labels, owner_identity, document_id=None
    ):
        return self._chunks[:limit]


def make_chunk(text):
    return RetrievedChunk(
        chunk_id="chunk-1",
        revision_id="revision-1",
        document_id="document-1",
        text=text,
        score=1.0,
        source_url="https://example.com/doc",
        final_url="https://example.com/doc",
        heading_path=("Reference",),
        access_labels=("public",),
        char_start=None,
        char_end=None,
        quote="",
        citation_origin="chunk_evidence",
    )


def build_service(text):
    return RagAnswerService(RagRetrievalService(FakeRepository([make_chunk(text)])))


class QuantityQuestionTests(unittest.IsolatedAsyncioTestCase):
    async def test_abstains_when_statement_names_topic_but_no_quantity(self):
        service = build_service(
            "Each project has one owner and optional collaborators."
        )

        result = await service.answer(query=MAX_COLLABORATORS)

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.citations, ())

    async def test_answers_when_statement_contains_digit(self):
        service = build_service("Each project supports up to 20 collaborators.")

        result = await service.answer(query=MAX_COLLABORATORS)

        self.assertFalse(result.insufficient_evidence)
        self.assertEqual(len(result.citations), 1)

    async def test_answers_when_statement_contains_number_word(self):
        service = build_service("A project can have at most five collaborators.")

        result = await service.answer(query=MAX_COLLABORATORS)

        self.assertFalse(result.insufficient_evidence)

    async def test_one_next_to_topic_term_answers_how_many(self):
        service = build_service(
            "Each project has one owner and optional collaborators."
        )

        result = await service.answer(query=HOW_MANY_OWNERS)

        self.assertFalse(result.insufficient_evidence)
        self.assertEqual(len(result.citations), 1)

    async def test_non_quantity_question_is_unaffected(self):
        service = build_service("Use an API key to authenticate every request.")

        result = await service.answer(query="How do I authenticate requests?")

        self.assertFalse(result.insufficient_evidence)


if __name__ == "__main__":
    unittest.main()
