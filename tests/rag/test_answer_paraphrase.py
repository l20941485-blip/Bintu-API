import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk

TRANSFORMER_TEXT = (
    "The Transformer architecture was proposed in 2017 by researchers at Google. "
    "It replaces recurrence with self-attention, which allows far greater "
    "parallelization during training."
)


class FakeRepository:
    def __init__(self, chunks):
        self._chunks = chunks

    async def search_chunks(
        self, *, query, limit, access_labels, owner_identity, document_id=None
    ):
        return self._chunks[:limit]


def make_chunk(chunk_id, text, heading_path):
    return RetrievedChunk(
        chunk_id=chunk_id,
        revision_id="revision-1",
        document_id="document-1",
        text=text,
        score=1.0,
        source_url="https://example.com/transformer",
        final_url="https://example.com/transformer",
        heading_path=heading_path,
        access_labels=("public",),
    )


def make_service():
    chunk = make_chunk(
        "chunk-transformer",
        f"## History\n\n{TRANSFORMER_TEXT}",
        ("Transformer (deep learning)", "History"),
    )
    return RagAnswerService(RagRetrievalService(FakeRepository([chunk])))


class ParaphraseAnswerTests(unittest.IsolatedAsyncioTestCase):
    async def test_main_contribution_question_answers_from_proposal_sentence(self):
        result = await make_service().answer(
            query="What is the main contribution of the Transformer paper?"
        )

        self.assertFalse(result.insufficient_evidence, result.abstention_reason)
        self.assertEqual(
            [c.chunk_id for c in result.citations], ["chunk-transformer"]
        )

    async def test_unrelated_subject_still_abstains(self):
        result = await make_service().answer(
            query="What is the main contribution of the Kubernetes paper?"
        )

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.citations, ())


if __name__ == "__main__":
    unittest.main(verbosity=2)
