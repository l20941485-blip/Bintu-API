"""Report-only evaluation on real-world excerpts with lexical-gap questions."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService
from tests.rag.evaluations.rag_evaluation import (
    CorpusRepository,
    _matches_span,
    _read_json,
)

EVALUATION_DIR = Path(__file__).parent
CORPUS_PATH = EVALUATION_DIR / "realistic_corpus.json"
QUESTIONS_PATH = EVALUATION_DIR / "realistic_questions.json"
TOP_K = 5


def classify(question: dict[str, Any], answer: Any) -> str:
    spans = question["expected_evidence_spans"]
    if not spans:
        abstained = (
            answer.insufficient_evidence
            and not answer.answer
            and not answer.citations
        )
        return "correct_abstention" if abstained else "unsupported_answer"
    expected = {span["chunk_id"] for span in spans}
    covered = {
        span["chunk_id"]
        for span in spans
        if any(
            citation.source_url == span["source_url"]
            and _matches_span(citation.chunk_id, citation.quote, span)
            for citation in answer.citations
        )
    }
    if covered == expected:
        return "complete"
    if covered:
        return "partial"
    if answer.insufficient_evidence:
        return "missed"
    return "wrong_answer"


def _rate(count: int, total: int) -> float:
    return round(count / total, 4) if total else 1.0


def _by_answer_type(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    stats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        if row["answer_type"] is None:
            continue
        t = stats[row["answer_type"]]
        if row["retrieved_expected"] is None:
            t["refusals"] += 1
            t["correct_abstention"] += row["outcome"] == "correct_abstention"
        else:
            t["answerable"] += 1
            t["complete"] += row["outcome"] == "complete"
            t["wrong_answer"] += row["outcome"] == "wrong_answer"
    return {
        k: {
            "answerable": v["answerable"],
            "complete": v["complete"],
            "wrong_answer": v["wrong_answer"],
            "refusals": v["refusals"],
            "correct_abstention": v["correct_abstention"],
            "complete_rate": _rate(v["complete"], v["answerable"]),
            "correct_abstention_rate": _rate(v["correct_abstention"], v["refusals"]),
        }
        for k, v in sorted(stats.items())
    }


async def evaluate(
    corpus_path: Path = CORPUS_PATH, questions_path: Path = QUESTIONS_PATH
) -> dict[str, Any]:
    corpus = _read_json(corpus_path)
    questions = _read_json(questions_path)["questions"]
    service = RagAnswerService(RagRetrievalService(CorpusRepository(corpus)))
    rows: list[dict[str, Any]] = []
    for question in questions:
        answer = await service.answer(
            query=question["question"],
            limit=TOP_K,
            access_labels=tuple(question["access_labels"]),
            owner_identity=question["owner_identity"],
            document_id=question.get("document_id"),
        )
        expected = {s["chunk_id"] for s in question["expected_evidence_spans"]}
        retrieved = {chunk.chunk_id for chunk in answer.retrieved_chunks}
        rows.append(
            {
                "id": question["id"],
                "query_class": question["query_class"],
                "answer_type": question.get("answer_type"),
                "question": question["question"],
                "outcome": classify(question, answer),
                "retrieved_expected": bool(expected & retrieved) if expected else None,
                "abstention_reason": answer.abstention_reason,
            }
        )
    by_class: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        by_class[row["query_class"]][row["outcome"]] += 1
    answerable = [r for r in rows if r["retrieved_expected"] is not None]
    refusals = [r for r in rows if r["retrieved_expected"] is None]

    def count(items: list[dict[str, Any]], outcome: str) -> int:
        return sum(r["outcome"] == outcome for r in items)

    return {
        "mode": "report_only",
        "question_count": len(rows),
        "summary": {
            "answerable_questions": len(answerable),
            "retrieved_expected_rate": _rate(
                sum(bool(r["retrieved_expected"]) for r in answerable), len(answerable)
            ),
            "complete_rate": _rate(count(answerable, "complete"), len(answerable)),
            "partial_rate": _rate(count(answerable, "partial"), len(answerable)),
            "missed_rate": _rate(count(answerable, "missed"), len(answerable)),
            "wrong_answer_rate": _rate(count(answerable, "wrong_answer"), len(answerable)),
            "refusal_questions": len(refusals),
            "correct_abstention_rate": _rate(
                count(refusals, "correct_abstention"), len(refusals)
            ),
        },
        "by_query_class": {k: dict(v) for k, v in sorted(by_class.items())},
        "by_answer_type": _by_answer_type(rows),
        "questions": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--corpus", type=Path, default=CORPUS_PATH)
    parser.add_argument("--questions", type=Path, default=QUESTIONS_PATH)
    args = parser.parse_args(argv)
    report = asyncio.run(evaluate(args.corpus, args.questions))
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    print(json.dumps(report["by_query_class"], indent=2))
    print(json.dumps(report["by_answer_type"], indent=2))
    for row in report["questions"]:
        if row["outcome"] not in {"complete", "correct_abstention"}:
            print(row["id"], row["outcome"], row["abstention_reason"], "|", row["question"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
