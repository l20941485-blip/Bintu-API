"""Smoke test for the retrieval evaluation harness.

Runs the harness on a tiny 3-question subset against a throwaway PostgreSQL
+ pgvector database. Skipped when BINTU_EVAL_DATABASE_URL is not set, so the
suite stays green in environments without a database.

The subset exercises: a keyword question, a multi-document question, and a
no-answer question. It asserts that the harness produces a well-formed result
with metrics in range and records no-answer top-1 scores.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

run_eval = pytest.importorskip("eval.run_eval")

DATABASE_URL = os.getenv("BINTU_EVAL_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="BINTU_EVAL_DATABASE_URL not set; needs a throwaway PostgreSQL+pgvector",
)

SUBSET_IDS = {"q01", "q10", "qa01"}


@pytest.fixture(scope="module")
def subset_result() -> dict:
    questions = run_eval.load_questions(EVAL_DIR / "questions.yaml")
    subset = [q for q in questions if q.id in SUBSET_IDS]
    assert len(subset) == 3, "expected a 3-question subset"
    return run_eval.run(DATABASE_URL, subset, (1, 5))


def test_produces_aggregate_metrics(subset_result: dict) -> None:
    aggregate = subset_result["aggregate"]
    for mode in ("vector", "hybrid"):
        for k in ("1", "5"):
            stats = aggregate[mode][k]
            assert 0.0 <= stats["recall_at_k"] <= 1.0
            assert stats["n"] == 3


def test_no_answer_question_is_recorded(subset_result: dict) -> None:
    qa01 = next(q for q in subset_result["per_question"] if q["id"] == "qa01")
    assert qa01["type"] == "no-answer"
    for mode in ("vector", "hybrid"):
        score = qa01["retrievals"][f"{mode}@k=1"]["top1_score"]
        assert score >= 0.0
