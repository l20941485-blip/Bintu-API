import unittest

from tests.rag.test_answer_paraphrase import make_service


class RelatedPassageTests(unittest.IsolatedAsyncioTestCase):
    async def test_abstention_returns_related_passage_for_named_entity(self):
        result = await make_service().answer(
            query="How many layers does the Transformer encoder have?"
        )

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.answer, "")
        self.assertEqual(result.abstention_reason, "below_term_threshold")
        self.assertEqual(
            [p.chunk_id for p in result.related_passages], ["chunk-transformer"]
        )

    async def test_unrelated_entity_returns_no_related_passages(self):
        result = await make_service().answer(
            query="How many layers does the Kubernetes scheduler have?"
        )

        self.assertTrue(result.insufficient_evidence)
        self.assertEqual(result.related_passages, ())

    async def test_answered_question_has_no_related_passages(self):
        result = await make_service().answer(
            query="What is the main contribution of the Transformer paper?"
        )

        self.assertFalse(result.insufficient_evidence)
        self.assertEqual(result.related_passages, ())


if __name__ == "__main__":
    unittest.main(verbosity=2)
