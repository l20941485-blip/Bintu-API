"""Unit tests for the retrieval-eval metric functions.

These tests need no database and always run. They cover recall@k, precision@k,
MRR, and no-answer handling using synthetic rows.
"""

from __future__ import annotations

import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pytest

run_eval = pytest.importorskip("eval.run_eval")

Q = run_eval.Question
R = run_eval.RelevantDoc


def _q(relevant: list[tuple[str, str]], qid: str = "q", qtype: str = "keyword") -> Q:
    return Q(
        id=qid,
        type=qtype,
        question="question",
        relevant=tuple(R(doc=d, substring=s) for d, s in relevant),
    )


def _row(doc: str, text: str, score: float = 1.0) -> dict:
    return {"document_id": doc, "text": text, "score": score}


@pytest.fixture(autouse=True)
def _aliases() -> None:
    run_eval.register_doc_aliases({})


def test_recall_hit_within_k() -> None:
    q = _q([("doc1", "target")])
    rows = [_row("doc1", "the target phrase here")]
    assert run_eval.recall_at_k(q, rows, 1) == 1.0


def test_recall_miss_when_outside_k() -> None:
    q = _q([("doc1", "target")])
    rows = [_row("other", "nope"), _row("doc1", "target here")]
    assert run_eval.recall_at_k(q, rows, 1) == 0.0
    assert run_eval.recall_at_k(q, rows, 2) == 1.0


def test_recall_requires_substring_match() -> None:
    q = _q([("doc1", "rare-token")])
    rows = [_row("doc1", "some unrelated text")]
    assert run_eval.recall_at_k(q, rows, 5) == 0.0


def test_recall_multi_document_any_hit() -> None:
    q = _q([("doc1", "alpha"), ("doc2", "beta")])
    rows = [_row("doc2", "contains beta")]
    assert run_eval.recall_at_k(q, rows, 3) == 1.0


def test_precision_counts_relevant_in_top_k() -> None:
    q = _q([("doc1", "hit")])
    rows = [
        _row("doc1", "hit"),
        _row("x", "noise"),
        _row("y", "noise"),
        _row("z", "noise"),
    ]
    assert run_eval.precision_at_k(q, rows, 4) == 0.25
    assert run_eval.precision_at_k(q, rows, 1) == 1.0


def test_precision_zero_when_k_zero_or_empty() -> None:
    q = _q([("doc1", "hit")])
    assert run_eval.precision_at_k(q, [], 3) == 0.0
    assert run_eval.precision_at_k(q, [_row("doc1", "hit")], 0) == 0.0


def test_mrr_first_relevant_rank() -> None:
    q = _q([("doc1", "hit")])
    rows = [_row("x", "noise"), _row("doc1", "hit"), _row("y", "noise")]
    assert run_eval.mrr(q, rows) == pytest.approx(0.5)


def test_mrr_zero_when_absent() -> None:
    q = _q([("doc1", "hit")])
    rows = [_row("x", "noise"), _row("y", "noise")]
    assert run_eval.mrr(q, rows) == 0.0


def test_no_answer_question_recall_and_mrr_are_zero() -> None:
    q = Q(id="qa", type="no-answer", question="unanswerable", relevant=())
    rows = [_row("doc1", "anything"), _row("doc2", "else")]
    assert run_eval.recall_at_k(q, rows, 5) == 0.0
    assert run_eval.precision_at_k(q, rows, 5) == 0.0
    assert run_eval.mrr(q, rows) == 0.0


def test_doc_aliases_map_fixture_ids_to_uuids() -> None:
    run_eval.register_doc_aliases({"doc1": "uuid-1"})
    q = _q([("doc1", "needle")])
    rows = [_row("uuid-1", "the needle is here")]
    assert run_eval.recall_at_k(q, rows, 1) == 1.0


def test_gate_fails_when_baseline_missing() -> None:
    result = {"aggregate": {"hybrid@kw=0.2": {"5": {"recall_at_k": 0.9}}}}
    ok, detail = run_eval.check_gate(result, None, 0.05)
    assert ok is False
    assert "baseline.json" in detail


def test_gate_passes_within_tolerance() -> None:
    result = {"aggregate": {"hybrid@kw=0.2": {"5": {"recall_at_k": 0.80}}}}
    baseline = {"aggregate": {"hybrid@kw=0.2": {"5": {"recall_at_k": 0.82}}}}
    ok, _ = run_eval.check_gate(result, baseline, 0.05)
    assert ok is True


def test_gate_fails_beyond_tolerance() -> None:
    result = {"aggregate": {"hybrid@kw=0.2": {"5": {"recall_at_k": 0.70}}}}
    baseline = {"aggregate": {"hybrid@kw=0.2": {"5": {"recall_at_k": 0.82}}}}
    ok, _ = run_eval.check_gate(result, baseline, 0.05)
    assert ok is False
