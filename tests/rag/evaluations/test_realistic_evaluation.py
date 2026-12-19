"""Fixture integrity tests for the report-only realistic evaluation."""

from __future__ import annotations

import unittest

from tests.rag.evaluations.rag_evaluation import _read_json
from tests.rag.evaluations.realistic_evaluation import (
    CORPUS_PATH,
    QUESTIONS_PATH,
    evaluate,
)


class RealisticEvaluationTests(unittest.IsolatedAsyncioTestCase):
    def test_expected_spans_exist_in_corpus(self) -> None:
        chunks = {
            chunk["chunk_id"]: chunk["text"]
            for document in _read_json(CORPUS_PATH)["documents"]
            for chunk in document["chunks"]
        }
        for question in _read_json(QUESTIONS_PATH)["questions"]:
            for span in question["expected_evidence_spans"]:
                self.assertIn(span["text"], chunks[span["chunk_id"]], question["id"])

    async def test_report_covers_every_question(self) -> None:
        questions = _read_json(QUESTIONS_PATH)["questions"]
        report = await evaluate()
        self.assertEqual(report["question_count"], len(questions))
        self.assertEqual({r["id"] for r in report["questions"]}, {q["id"] for q in questions})


if __name__ == "__main__":
    unittest.main()
