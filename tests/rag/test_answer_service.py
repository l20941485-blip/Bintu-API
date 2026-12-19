"""Contract tests for grounded RAG answer generation."""

from __future__ import annotations

import unittest
from unittest.mock import AsyncMock

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk


class FakeAnswerRepository:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self._chunks = chunks

    async def search_chunks(
        self,
        *,
        query: str,
        limit: int,
        access_labels: tuple[str, ...],
        owner_identity: str | None,
        document_id: str | None = None,
    ) -> list[RetrievedChunk]:
        return self._chunks[:limit]


def make_chunk(
    chunk_id: str,
    text: str,
    score: float,
    *,
    heading_path: tuple[str, ...] = ("Guide",),
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        revision_id="revision-1",
        document_id="document-1",
        text=text,
        score=score,
        source_url="https://example.com/original",
        final_url="https://example.com/final",
        heading_path=heading_path,
        access_labels=("public",),
    )


class RagAnswerServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_answers_from_retrieved_evidence(self) -> None:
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
        self.assertEqual(result.answer, "Use an API key.")
        self.assertEqual(len(result.citations), 1)
        self.assertEqual(result.citations[0].chunk_id, "chunk-auth")
        self.assertEqual(
            result.citations[0].source_url,
            "https://example.com/original",
        )

    async def test_combines_evidence_from_multiple_chunks(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-auth",
                    "## Authentication\n\nUse an API key.",
                    1.0,
                    heading_path=("Guide", "Authentication"),
                ),
                make_chunk(
                    "chunk-rate-limits",
                    "## Rate limits\n\nRequests are limited to 100 per minute.",
                    0.8,
                    heading_path=("Guide", "Rate limits"),
                ),
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(
            query="How do I use authentication and what are the rate limits?"
        )

        self.assertFalse(result.insufficient_evidence)
        self.assertEqual(
            result.answer,
            "Use an API key. Requests are limited to 100 per minute.",
        )
        self.assertEqual(
            [citation.chunk_id for citation in result.citations],
            ["chunk-auth", "chunk-rate-limits"],
        )

    async def test_excludes_irrelevant_evidence(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-introduction",
                    "## Introduction\n\nThis guide explains the product.",
                    0.9,
                    heading_path=("Guide", "Introduction"),
                ),
                make_chunk(
                    "chunk-auth",
                    "## Authentication\n\nUse an API key.",
                    0.8,
                    heading_path=("Guide", "Authentication"),
                ),
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I authenticate?")

        self.assertEqual(result.answer, "Use an API key.")
        self.assertEqual(
            [citation.chunk_id for citation in result.citations],
            ["chunk-auth"],
        )

    async def test_selects_only_strongest_statement_support_for_a_clause(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-key-rotation",
                    "Project API keys rotate every 90 days.",
                    1.0,
                ),
                make_chunk(
                    "chunk-project-isolation",
                    "Projects isolate data and API keys.",
                    0.9,
                ),
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(
            query="When should project API keys rotate?"
        )

        self.assertEqual(
            result.answer,
            "Project API keys rotate every 90 days.",
        )
        self.assertEqual(
            [citation.chunk_id for citation in result.citations],
            ["chunk-key-rotation"],
        )
        self.assertTrue(
            all(
                statement in citation.quote
                for statement in result.answer.splitlines()
                for citation in result.citations
                if citation.chunk_id == "chunk-key-rotation"
            )
        )

    async def test_does_not_duplicate_identical_evidence(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-auth",
                    "## Authentication\n\nUse an API key.",
                    1.0,
                    heading_path=("Guide", "Authentication"),
                ),
                make_chunk(
                    "chunk-auth-duplicate",
                    "## Authentication\n\nUse an API key.",
                    0.9,
                    heading_path=("Guide", "Authentication"),
                ),
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I use authentication?")

        self.assertEqual(result.answer, "Use an API key.")
        self.assertEqual(
            [citation.chunk_id for citation in result.citations],
            ["chunk-auth"],
        )

    async def test_marks_insufficient_evidence_without_chunks(self) -> None:
        service = RagAnswerService(
            RagRetrievalService(FakeAnswerRepository([]))
        )

        result = await service.answer(query="How do I authenticate?")

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.answer, "")
        self.assertEqual(result.citations, ())



    async def test_marks_insufficient_evidence_when_no_terms_match(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-unrelated",
                    "## Billing\n\nInvoices are issued monthly.",
                    0.7,
                    heading_path=("Guide", "Billing"),
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(query="How do I rotate webhooks?")

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.answer, "")
        self.assertEqual(result.citations, ())

    async def test_rejects_blank_query(self) -> None:
        service = RagAnswerService(
            RagRetrievalService(FakeAnswerRepository([]))
        )

        with self.assertRaises(ValueError):
            await service.answer(query="   ")


    async def test_retains_complete_try_except_workflow(self) -> None:
        repository = FakeAnswerRepository(
            [
                make_chunk(
                    "chunk-try-workflow",
                    (
                        "The try statement works as follows.\n\n"
                        "First, the try clause is executed, and Python begins "
                        "running the statements inside that clause.\n\n"
                        "If no exception occurs, the except clause is skipped "
                        "and execution of the try statement is finished.\n\n"
                        "If an exception occurs during execution of the try "
                        "clause, the rest of the clause is skipped.\n\n"
                        "If an exception occurs and its type matches the "
                        "exception named after the except keyword, the except "
                        "clause is executed.\n\n"
                        "If an exception occurs and no except clause matches, "
                        "the exception is re-raised after the try statement."
                    ),
                    1.0,
                    heading_path=("Tutorial", "Errors and Exceptions"),
                )
            ]
        )
        service = RagAnswerService(RagRetrievalService(repository))

        result = await service.answer(
            query="How does try except handle exceptions in Python?"
        )

        self.assertFalse(result.insufficient_evidence)
        self.assertIn("First, the try clause is executed", result.answer)
        self.assertIn("the except clause is skipped", result.answer)
        self.assertIn("the except clause is executed", result.answer)
        self.assertIn("the exception is re-raised", result.answer)
        self.assertEqual(
            [citation.chunk_id for citation in result.citations],
            ["chunk-try-workflow"],
        )


    def test_min_matches_required_scales_with_clause_size(self) -> None:
        self.assertEqual(RagAnswerService._min_matches_required(frozenset({"api"})), 1)
        self.assertEqual(RagAnswerService._min_matches_required(frozenset({"api", "key"})), 1)
        self.assertEqual(
            RagAnswerService._min_matches_required(
                frozenset({"find", "document", "where", "can", "api", "key"})
            ),
            2,
        )
        self.assertEqual(
            RagAnswerService._min_matches_required(
                frozenset({"t1", "t2", "t3", "t4", "t5", "t6", "t7"})
            ),
            3,
        )
        self.assertEqual(
            RagAnswerService._min_matches_required(
                frozenset({"t1", "t2", "t3", "t4", "t5", "t6", "t7", "t8", "t9"})
            ),
            4,
        )

    def test_has_distinctive_match_accepts_three_char_terms_and_gates_long_clauses(self) -> None:
        short_distinctive = RagAnswerService._distinctive_terms(frozenset({"api", "key"}))
        self.assertIn("api", short_distinctive)
        self.assertIn("key", short_distinctive)

        service = RagAnswerService(RagRetrievalService(FakeAnswerRepository(())))
        self.assertTrue(
            service._has_distinctive_match(
                "Use an API key.",
                ("Guide", "Authentication"),
                frozenset({"api", "key", "document"}),
            )
        )

        long_clause_terms = frozenset({"rate", "limit", "per", "minute"})
        distinctive = RagAnswerService._distinctive_terms(long_clause_terms)
        self.assertTrue(
            service._has_distinctive_match(
                "Requests are limited to 100 per minute.",
                ("Guide", "Rate limits"),
                distinctive,
            )
        )
        self.assertFalse(
            service._has_distinctive_match(
                "Use an API key.",
                ("Guide", "Authentication"),
                distinctive,
            )
        )

class OwnerIdentityAnswerRepository:
    def __init__(self) -> None:
        self.search_chunks = AsyncMock(return_value=[])


class RagOwnerIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_passes_owner_identity_to_repository(self) -> None:
        repository = OwnerIdentityAnswerRepository()
        service = RagAnswerService(RagRetrievalService(repository))

        await service.answer(
            query="How do I use authentication?",
            access_labels=("public",),
            owner_identity="user-1",
            document_id=None,
        )

        repository.search_chunks.assert_awaited_once_with(
            query="How do I use authentication?",
            limit=5,
            access_labels=("public",),
            owner_identity="user-1",
            document_id=None,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
