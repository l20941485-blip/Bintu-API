"""Regression tests for fenced-prose recovery and required entity terms."""

from __future__ import annotations

import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk


def make_chunk(
    chunk_id: str, text: str, heading_path: tuple[str, ...]
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        revision_id="revision-1",
        document_id="document-1",
        text=text,
        score=1.0,
        source_url="https://example.com/original",
        final_url="https://example.com/final",
        heading_path=heading_path,
        access_labels=("public",),
    )


class StaticRepository:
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
        return list(self._chunks)[:limit]


def make_service(*chunks: RetrievedChunk) -> RagAnswerService:
    return RagAnswerService(RagRetrievalService(StaticRepository(list(chunks))))


FENCED_PROSE = (
    "```shell\n"
    "GET /metrics exposes Prometheus request counts, error counts, latency "
    "histograms, and cache hit/miss counters. Metrics use route templates "
    "rather than request URLs and do not include scraped content.\n"
    "```"
)


class FencedProseTests(unittest.IsolatedAsyncioTestCase):
    async def test_prose_inside_a_fence_is_answerable(self) -> None:
        service = make_service(
            make_chunk("chunk-metrics", FENCED_PROSE, ("Live API", "Health check"))
        )
        answer = await service.answer(
            query="What does the /metrics endpoint expose?",
            access_labels=("public",),
        )
        self.assertFalse(answer.insufficient_evidence)
        self.assertIn("Prometheus", answer.answer)

    def test_real_code_inside_a_fence_stays_excluded(self) -> None:
        service = make_service()
        text = (
            "```python\n"
            "response = client.get('/metrics', headers={'X-API-Key': key})\n"
            "# This comment has many words in it to look like a sentence.\n"
            "print(response.json())\n"
            "```"
        )
        self.assertEqual(service._candidate_statements(text), [])


class EntityTermTests(unittest.IsolatedAsyncioTestCase):
    def test_entity_extraction(self) -> None:
        service = make_service()
        self.assertEqual(
            service._entity_terms("What is the capital of France?"),
            frozenset({"france"}),
        )
        self.assertEqual(
            service._entity_terms("What is the API rate limit?"), frozenset()
        )
        self.assertEqual(
            service._entity_terms("How To Connect Claude To The Endpoint"),
            frozenset(),
        )

    async def test_missing_entity_refuses(self) -> None:
        service = make_service(
            make_chunk(
                "chunk-gambia",
                "## Gambia\n\nBanjul is the capital city of The Gambia.",
                ("Gambia",),
            )
        )
        answer = await service.answer(
            query="What is the capital of France?", access_labels=("public",)
        )
        self.assertTrue(answer.insufficient_evidence)

    async def test_present_entity_still_answers(self) -> None:
        service = make_service(
            make_chunk(
                "chunk-gambia",
                "## Gambia\n\nBanjul is the capital city of The Gambia.",
                ("Gambia",),
            )
        )
        answer = await service.answer(
            query="What is the capital of Gambia?", access_labels=("public",)
        )
        self.assertFalse(answer.insufficient_evidence)


RESERVED = (
    "As described in Registry Notes 14 and 22, a number of namespaces such as "
    "demo.alpha and demo.beta are maintained for training purposes. These "
    "namespaces may be used as illustrative examples in documents without prior "
    "coordination with us. They are not available for registration or transfer."
)


class PronounFollowerTests(unittest.IsolatedAsyncioTestCase):
    async def test_pronoun_followers_complete_the_answer(self) -> None:
        service = make_service(
            make_chunk(
                "iana-c1", RESERVED, ("Reserved Namespaces", "Demonstration namespaces")
            )
        )
        answer = await service.answer(
            query="Can I register demo.beta?", access_labels=("public",)
        )
        self.assertFalse(answer.insufficient_evidence)
        self.assertIn("not available for registration or transfer", answer.answer)


if __name__ == "__main__":
    unittest.main(verbosity=2)
