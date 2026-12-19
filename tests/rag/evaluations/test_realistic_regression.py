"""Regression floors for the report-only realistic evaluation sets."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from tests.rag.evaluations.realistic_evaluation import evaluate

D = Path(__file__).parent
BASELINE = D / "realistic_baseline.json"
SETS = {
    "v1": ("realistic_corpus.json", "realistic_questions.json"),
    "v2": ("realistic_corpus_v2.json", "realistic_questions_v2.json"),
    "v3": ("realistic_corpus_v2.json", "realistic_questions_v3.json"),
}
FLOORS = ("complete_rate", "correct_abstention_rate", "retrieved_expected_rate")
CEILINGS = ("wrong_answer_rate",)


async def run_set(name: str) -> dict:
    corpus, questions = SETS[name]
    return await evaluate(D / corpus, D / questions)


class RealisticRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_regression_against_baseline(self) -> None:
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
        for name in SETS:
            report = await run_set(name)
            summary = report["summary"]
            for key in FLOORS:
                with self.subTest(set=name, metric=key):
                    self.assertGreaterEqual(summary[key], baseline[name][key])
            for key in CEILINGS:
                with self.subTest(set=name, metric=key):
                    self.assertLessEqual(summary[key], baseline[name][key])
            for kind, base in baseline[name].get("by_answer_type", {}).items():
                now = report["by_answer_type"][kind]
                for key in ("complete_rate", "correct_abstention_rate"):
                    with self.subTest(set=name, answer_type=kind, metric=key):
                        self.assertGreaterEqual(now[key], base[key])
                with self.subTest(set=name, answer_type=kind, metric="wrong_answer"):
                    self.assertLessEqual(now["wrong_answer"], base["wrong_answer"])
