"""Unit tests for the eval runner and check helpers.

No network calls and no API keys are exercised here.
"""

import json
import tempfile
from pathlib import Path

from evals.run import (
    all_answer_cases_abstained,
    category_report,
    citation_covers_answer,
    compare,
    grade,
    latency_stats,
    pct,
    percentile,
    save_results,
)
from evals.checks import answer_has_expected, normalize, verify_span


def test_abstained_answer_is_not_ok():
    case = {
        "id": "num-banjul-pop",
        "type": "numeric",
        "query": "What is the population of Banjul city proper (2024 census)?",
        "expect_regex": r"(26,461|31,301)",
    }
    row = grade(case, 200, {"answer": "", "insufficient_evidence": True, "citations": []})
    assert row["abstained"] is True
    assert row["answer_ok"] is False


def test_expected_abstain_is_ok():
    case = {"id": "abs-worldcup", "type": "abstain", "query": "Who won the 2018 FIFA World Cup?", "expect_abstain": True}
    row = grade(case, 200, {"answer": "", "insufficient_evidence": True, "citations": []})
    assert row["answer_ok"] is True


def test_answer_has_expected_normalizes_case_and_spaces():
    assert answer_has_expected("  Adama Barrow   ", ["barrow"]) is True
    assert answer_has_expected("Adama Barrow", ["Lowe"]) is False


def test_answer_has_expected_matches_banjul_both_census_values():
    for answer in (
        "The population is 26,461.",
        "31,301 people live in the city proper.",
        "Banjul's population was 31,301 in 2013.",
    ):
        assert answer_has_expected(answer, ["26,461", "31,301"]) is True
    assert answer_has_expected("1,234,567", ["26,461", "31,301"]) is False


def test_verify_span():
    source = "Banjul has 26,461 residents."
    assert verify_span(source, 0, 6, "Banjul") is True
    assert verify_span(source, 0, 6, "banjul") is True  # normalization applied
    assert verify_span(source, 0, 5, "Banjul") is False  # wrong slice
    assert verify_span(source, 100, 200, "nope") is False  # out of range


def test_normalize_collapses_whitespace():
    assert normalize("a   b\tc\n") == "a b c"


def test_all_answer_cases_abstained_guard_triggers():
    cases = [
        {"id": "num-banjul-pop", "type": "numeric", "query": "q"},
        {"id": "abs-worldcup", "type": "abstain", "query": "q2", "expect_abstain": True},
    ]
    rows = [
        {"id": "num-banjul-pop", "type": "numeric", "abstained": True, "answer_ok": False},
        {"id": "abs-worldcup", "type": "abstain", "abstained": True, "answer_ok": True},
    ]
    assert all_answer_cases_abstained(cases, rows) is True


def test_all_answer_cases_abstained_guard_does_not_trigger():
    cases = [
        {"id": "num-banjul-pop", "type": "numeric", "query": "q"},
        {"id": "abs-worldcup", "type": "abstain", "query": "q2", "expect_abstain": True},
    ]
    rows = [
        {"id": "num-banjul-pop", "type": "numeric", "abstained": False, "answer_ok": True},
        {"id": "abs-worldcup", "type": "abstain", "abstained": True, "answer_ok": True},
    ]
    assert all_answer_cases_abstained(cases, rows) is False
    assert all_answer_cases_abstained(cases, []) is False
    assert all_answer_cases_abstained([], []) is False


def test_all_answer_cases_abstained_skips_needs_review():
    cases = [
        {"id": "rf-multi-hop", "type": "entity", "query": "q", "category": "multi_hop", "needs_review": True},
        {"id": "num-banjul-pop", "type": "numeric", "query": "q2", "category": "research_fact"},
    ]
    rows = [
        {"id": "rf-multi-hop", "type": "entity", "abstained": True, "answer_ok": False},
        {"id": "num-banjul-pop", "type": "numeric", "abstained": True, "answer_ok": False},
    ]
    assert all_answer_cases_abstained(cases, rows) is True


def test_grade_includes_category_and_covers():
    case = {
        "id": "rf-multi-hop",
        "type": "entity",
        "category": "multi_hop",
        "query": "Who is the mayor of the city whose population is 26,461?",
        "must_include": ["Lowe"],
        "expect_any": ["Lowe"],
    }
    row = grade(case, 200, {
        "answer": "The mayor is Lowe.",
        "citations": [{"quote": "The mayor is Lowe.", "char_start": 0, "char_end": 19, "verification_status": "verified"}],
    })
    assert row["category"] == "multi_hop"
    assert row["answer_ok"] is True
    assert row["citation_covers_answer"] is True


def test_grade_citation_covers_answer_false_when_missing():
    case = {
        "id": "rf-multi-hop",
        "type": "entity",
        "category": "multi_hop",
        "query": "q",
        "must_include": ["Lowe"],
        "expect_any": ["Lowe"],
    }
    row = grade(case, 200, {
        "answer": "The mayor is someone else.",
        "citations": [{"quote": "The mayor is someone else.", "char_start": 0, "char_end": 27, "verification_status": "verified"}],
    })
    assert row["citation_covers_answer"] is False


def test_grade_citation_covers_answer_none_when_no_must_include():
    case = {
        "id": "ent-banjul-mayor",
        "type": "entity",
        "category": "research_fact",
        "query": "Who is the mayor of Banjul?",
        "expect_any": ["Lowe"],
    }
    row = grade(case, 200, {
        "answer": "The mayor is Lowe.",
        "citations": [{"quote": "The mayor is Lowe.", "char_start": 0, "char_end": 19, "verification_status": "verified"}],
    })
    assert row["citation_covers_answer"] is None


def test_pct():
    rows = [{"answer_ok": True}, {"answer_ok": False}, {"answer_ok": True}]
    assert pct(rows, "answer_ok") == "67% (2/3)"
    assert pct([], "answer_ok") == "n/a"


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile([], 50) is None


def test_latency_stats():
    rows = [{"seconds": 1.0}, {"seconds": 2.0}, {"seconds": 3.0}]
    stats = latency_stats(rows)
    assert stats["count"] == 3
    assert stats["p50"] == 2.0
    assert stats["p90"] is not None


def test_category_report():
    cases = [
        {"id": "a", "type": "entity", "category": "research_fact", "query": "q", "expect_any": ["x"]},
        {"id": "b", "type": "abstain", "category": "near_miss_abstain", "query": "q2", "expect_abstain": True},
    ]
    rows = [
        {"id": "a", "type": "entity", "category": "research_fact", "answer_ok": True,
         "citation_present": True, "span_non_null": True, "verified": True,
         "citation_covers_answer": True, "seconds": 1.0},
        {"id": "b", "type": "abstain", "category": "near_miss_abstain", "answer_ok": True,
         "citation_present": False, "span_non_null": False, "verified": False,
         "citation_covers_answer": None, "seconds": 0.5},
    ]
    report = category_report(cases, rows)
    assert "research_fact" in report
    assert "near_miss_abstain" in report
    assert report["research_fact"]["answer_ok"] == "100% (1/1)"
    assert report["research_fact"]["citation_covers_answer"] == "100% (1/1)"
    assert report["near_miss_abstain"]["citation_covers_answer"] == "n/a"
    assert report["research_fact"]["latency"]["p50"] == 1.0


def test_compare_writes_deltas(tmp_path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    a.write_text(json.dumps({
        "timestamp": "20260101T000000Z",
        "category_report": {
            "research_fact": {"n": 2, "answer_ok_count": 1, "latency": {"p50": 1.0, "p90": 2.0}},
            "near_miss_abstain": {"n": 1, "answer_ok_count": 1, "latency": {"p50": 0.5, "p90": 0.5}},
        },
    }))
    b.write_text(json.dumps({
        "timestamp": "20260102T000000Z",
        "category_report": {
            "research_fact": {"n": 2, "answer_ok_count": 2, "latency": {"p50": 1.5, "p90": 2.5}},
            "near_miss_abstain": {"n": 1, "answer_ok_count": 0, "latency": {"p50": 0.8, "p90": 0.8}},
        },
    }))
    out = compare(str(a), str(b))
    assert "+50.00pt" in out
    assert "-100.00pt" in out
    assert "+0.500s" in out