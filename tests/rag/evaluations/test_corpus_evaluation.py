"""Regression gates for the offline RAG quality corpus."""

from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from tests.rag.evaluations.rag_evaluation import (
    QUERY_CLASSES,
    evaluate_corpus,
    load_evaluation_data,
    main,
)


class RagCorpusEvaluationTests(unittest.IsolatedAsyncioTestCase):
    async def test_representative_corpus_meets_quality_thresholds(self) -> None:
        report = await evaluate_corpus()

        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["dataset"]["document_count"], 20)
        self.assertEqual(report["dataset"]["question_count"], 60)
        self.assertEqual(
            set(report["dataset"]["query_class_counts"]),
            QUERY_CLASSES,
        )
        self.assertEqual(len(report["questions"]), 60)
        self.assertTrue(
            all(item["passed"] for item in report["thresholds"].values())
        )
        self.assertGreaterEqual(
            report["baseline_comparison"]["absolute_improvement"],
            0.10,
        )
        self.assertGreater(report["metrics"]["citation_accuracy"], 0.6892)
        self.assertGreater(report["metrics"]["grounding_rate"], 0.62)
        self.assertGreater(report["metrics"]["precision_at_5"], 0.28)
        self.assertGreaterEqual(report["metrics"]["retrieval_hit_rate"], 0.96)
        self.assertGreaterEqual(report["metrics"]["complete_evidence_rate"], 0.90)
        self.assertGreaterEqual(report["metrics"]["evidence_coverage"], 0.90)
        self.assertEqual(report["metrics"]["refusal_correctness"], 1.0)
        self.assertEqual(report["metrics"]["unsupported_answer_rate"], 0.0)
        self.assertGreaterEqual(
            report["metrics"]["retrieval_precision_at_5"],
            0.28,
        )
        self.assertGreaterEqual(report["metrics"]["latency_ms_mean"], 0)
        self.assertGreaterEqual(report["metrics"]["cost_proxy_tokens_total"], 0)

    async def test_quality_metrics_are_deterministic(self) -> None:
        first = await evaluate_corpus()
        second = await evaluate_corpus()

        stable_metrics = {
            key: value
            for key, value in first["metrics"].items()
            if not key.startswith("latency_ms_")
        }
        repeated_stable_metrics = {
            key: value
            for key, value in second["metrics"].items()
            if not key.startswith("latency_ms_")
        }
        self.assertEqual(stable_metrics, repeated_stable_metrics)

        for first_question, second_question in zip(
            first["questions"],
            second["questions"],
            strict=True,
        ):
            first_question.pop("latency_ms")
            second_question.pop("latency_ms")
            self.assertEqual(first_question, second_question)

    async def test_cli_writes_machine_readable_report_and_enforces_thresholds(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            report_path = Path(temp_dir) / "report.json"
            self.assertEqual(
                await asyncio.to_thread(
                    main,
                    ["--output", str(report_path), "--check"],
                ),
                0,
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "passed")
            self.assertIn("citation_accuracy_improvement", report["thresholds"])

    def test_dataset_spans_urls_and_refusal_labels_are_valid(self) -> None:
        corpus, questions, _ = load_evaluation_data()
        self.assertEqual(len(corpus["documents"]), 20)
        self.assertEqual(len(questions), 60)

        for question in questions:
            self.assertEqual(
                question["require_citations"],
                bool(question["expected_evidence_spans"]),
            )
            self.assertEqual(
                question["expected_refusal"],
                not question["expected_evidence_spans"],
            )
