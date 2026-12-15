"""Entailment tests: shared nouns must not answer a question's constraint."""

from __future__ import annotations

import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService
from tests.rag.test_answer_service import FakeAnswerRepository, make_chunk


class AnswerEntailmentTests(unittest.IsolatedAsyncioTestCase):
    async def test_unmatched_qualifier_abstains(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "ops-c0",
                    "If an incident spans multiple regions, restore the latest "
                    "eligible backup in the original region first.",
                    1.0,
                    heading_path=("Operations manual", "Recovery"),
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(
            query="Are backups copied to a second region?"
        )

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.abstention_reason, "not_entailed")

    async def test_matching_qualifier_still_answers(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "ops-c1",
                    "Backups are copied to a second region every night.",
                    1.0,
                    heading_path=("Operations manual", "Recovery"),
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(
            query="Are backups copied to a second region?"
        )

        self.assertFalse(result.insufficient_evidence)

    async def test_multi_factor_satisfies_second_factor(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "auth-c1",
                    "Multi-factor authentication is required for owner accounts.",
                    1.0,
                    heading_path=("Security", "Authentication"),
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(
            query="Do owner accounts need a second login factor?"
        )

        self.assertFalse(result.insufficient_evidence)
