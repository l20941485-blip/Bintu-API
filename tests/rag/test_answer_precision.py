"""Precision tests: coincidental word matches must not produce answers."""

from __future__ import annotations

import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService
from tests.rag.test_answer_service import FakeAnswerRepository, make_chunk


class AnswerPrecisionTests(unittest.IsolatedAsyncioTestCase):
    async def test_title_word_plus_function_word_is_not_enough(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "bintu-c0",
                    "It applies a 60-request per-minute process-local burst limit.",
                    1.0,
                    heading_path=("Bintu-API",),
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How much does Bintu cost per month?")

        self.assertTrue(result.insufficient_evidence)

    async def test_heading_only_topic_match_still_answers(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-auth",
                    "## Authentication\n\nUse an API key.",
                    1.0,
                    heading_path=("Guide", "Authentication"),
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I authenticate?")

        self.assertFalse(result.insufficient_evidence)


if __name__ == "__main__":
    unittest.main()
