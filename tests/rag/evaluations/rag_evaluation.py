"""Offline, deterministic corpus evaluation for keyword RAG."""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk

EVALUATION_DIR = Path(__file__).parent
CORPUS_PATH = EVALUATION_DIR / "corpus.json"
QUESTIONS_PATH = EVALUATION_DIR / "questions.json"
THRESHOLDS_PATH = EVALUATION_DIR / "thresholds.json"
BASELINE_PATH = EVALUATION_DIR / "baseline.json"
TOP_K = 5
QUERY_CLASSES = frozenset(
    {
        "exact_fact",
        "paraphrased_fact",
        "multi_hop_fact",
        "definition",
        "comparison",
        "negative_unsupported",
        "ambiguous",
        "long_document",
    }
)


class CorpusRepository:
    """Offline adapter matching the deployed keyword scoring and filters."""

    def __init__(self, corpus: dict[str, Any]) -> None:
        self._chunks: list[tuple[dict[str, Any], RetrievedChunk]] = []
        seen_chunk_ids: set[str] = set()
        for document in corpus["documents"]:
            for chunk in document["chunks"]:
                chunk_id = chunk["chunk_id"]
                if chunk_id in seen_chunk_ids:
                    raise ValueError(f"Duplicate corpus chunk_id: {chunk_id}")
                seen_chunk_ids.add(chunk_id)
                self._chunks.append(
                    (
                        document,
                        RetrievedChunk(
                            chunk_id=chunk_id,
                            revision_id=f"revision-{document['document_id']}",
                            document_id=document["document_id"],
                            text=chunk["text"],
                            score=0.0,
                            source_url=document["source_url"],
                            final_url=document["source_url"],
                            heading_path=tuple(chunk["heading_path"]),
                            access_labels=tuple(document["access_labels"]),
                        ),
                    )
                )

    async def search_chunks(
        self,
        *,
        query: str,
        limit: int,
        access_labels: tuple[str, ...],
        owner_identity: str | None,
        document_id: str | None = None,
    ) -> list[RetrievedChunk]:
        terms = re.findall(r"\w+", query.lower())
        ranked: list[RetrievedChunk] = []
        requested_labels = set(access_labels)

        for document, chunk in self._chunks:
            if document_id and document["document_id"] != document_id:
                continue
            owner = document["owner_identity"]
            if owner is not None and owner != owner_identity:
                continue
            labels = set(document["access_labels"])
            if requested_labels and not requested_labels.intersection(labels):
                continue

            searchable = (chunk.text + " " + " ".join(chunk.heading_path)).lower()
            score = sum(
                bool(re.search(rf"\b{re.escape(term)}\b", searchable))
                for term in terms
            )
            if score:
                ranked.append(replace(chunk, score=score / max(len(terms), 1)))

        ranked.sort(key=lambda chunk: (-chunk.score, chunk.chunk_id))
        return ranked[: max(limit, 1)]


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read evaluation data at {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Evaluation data at {path.name} must be a JSON object")
    return value


def load_evaluation_data() -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    corpus = _read_json(CORPUS_PATH)
    questions_data = _read_json(QUESTIONS_PATH)
    thresholds = _read_json(THRESHOLDS_PATH)

    documents = corpus.get("documents")
    questions = questions_data.get("questions")
    if not isinstance(documents, list) or not 20 <= len(documents) <= 50:
        raise ValueError("Evaluation corpus must contain 20 to 50 documents")
    if not isinstance(questions, list) or not 50 <= len(questions) <= 100:
        raise ValueError("Evaluation dataset must contain 50 to 100 questions")

    document_by_id: dict[str, dict[str, Any]] = {}
    chunks_by_id: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for document in documents:
        document_id = document.get("document_id")
        source_url = document.get("source_url")
        if not document_id or not source_url or document_id in document_by_id:
            raise ValueError("Each corpus document needs a unique ID and source URL")
        document_by_id[document_id] = document
        for chunk in document.get("chunks", []):
            chunk_id = chunk.get("chunk_id")
            text = chunk.get("text")
            if not chunk_id or not isinstance(text, str) or chunk_id in chunks_by_id:
                raise ValueError(f"Invalid or duplicate chunk in {document_id}")
            chunks_by_id[chunk_id] = (document, chunk)

    seen_question_ids: set[str] = set()
    observed_classes: set[str] = set()
    for question in questions:
        question_id = question.get("id")
        query_class = question.get("query_class")
        if not question_id or question_id in seen_question_ids:
            raise ValueError(f"Missing or duplicate question ID: {question_id}")
        if query_class not in QUERY_CLASSES:
            raise ValueError(f"Unknown query class for {question_id}: {query_class}")
        seen_question_ids.add(question_id)
        observed_classes.add(query_class)

        spans = question.get("expected_evidence_spans")
        if not isinstance(spans, list):
            raise ValueError(f"Expected evidence spans must be a list: {question_id}")
        expected_urls: list[str] = []
        for span in spans:
            match = chunks_by_id.get(span.get("chunk_id"))
            if match is None:
                raise ValueError(f"Unknown expected chunk in {question_id}")
            document, chunk = match
            source_url = span.get("source_url")
            text = span.get("text")
            if source_url != document["source_url"] or not text or text not in chunk["text"]:
                raise ValueError(f"Invalid evidence span or source URL in {question_id}")
            if source_url not in expected_urls:
                expected_urls.append(source_url)
        if question.get("expected_source_urls") != expected_urls:
            raise ValueError(f"Expected source URLs do not match evidence in {question_id}")
        if question.get("require_citations") != bool(spans):
            raise ValueError(f"Citation requirement does not match expected evidence in {question_id}")
        if question.get("expected_refusal") != (not spans):
            raise ValueError(f"Refusal label does not match expected evidence in {question_id}")
        if question.get("document_id") not in (None, *document_by_id):
            raise ValueError(f"Unknown document filter in {question_id}")

    if observed_classes != QUERY_CLASSES:
        missing = sorted(QUERY_CLASSES - observed_classes)
        raise ValueError(f"Evaluation is missing query classes: {', '.join(missing)}")
    return corpus, questions, thresholds


def _ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 1.0
    return round(numerator / denominator, 4)


def _matches_span(chunk_id: str, quote: str, span: dict[str, Any]) -> bool:
    return chunk_id == span["chunk_id"] and span["text"] in quote


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return round(ordered[max(math.ceil(percentile * len(ordered)) - 1, 0)], 3)


async def evaluate_corpus() -> dict[str, Any]:
    corpus, questions, thresholds = load_evaluation_data()
    baseline = _read_json(BASELINE_PATH)
    retrieval = RagRetrievalService(CorpusRepository(corpus))
    answer_service = RagAnswerService(retrieval)

    answerable_count = 0
    hit_count = 0
    complete_evidence_count = 0
    expected_span_count = 0
    found_span_count = 0
    selected_precision_scores: list[float] = []
    retrieval_precision_scores: list[float] = []
    required_citation_cases = 0
    complete_citation_cases = 0
    citation_count = 0
    correct_citation_count = 0
    grounded_answer_count = 0
    refusal_count = 0
    correct_refusal_count = 0
    unsupported_answer_count = 0
    latency_values: list[float] = []
    cost_proxy_total = 0
    results: list[dict[str, Any]] = []
    class_results: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for question in questions:
        spans = question["expected_evidence_spans"]
        expected_ids = {span["chunk_id"] for span in spans}
        started = time.perf_counter()
        answer = await answer_service.answer(
            query=question["question"],
            limit=TOP_K,
            access_labels=tuple(question["access_labels"]),
            owner_identity=question["owner_identity"],
            document_id=question.get("document_id"),
        )
        latency_ms = (time.perf_counter() - started) * 1000
        latency_values.append(latency_ms)

        retrieved = {chunk.chunk_id: chunk for chunk in answer.retrieved_chunks}
        retrieved_ids = set(retrieved)
        if spans:
            answerable_count += 1
            hit_count += bool(expected_ids.intersection(retrieved_ids))
            complete_evidence_count += expected_ids.issubset(retrieved_ids)
            expected_span_count += len(spans)
            found_span_count += sum(
                span["chunk_id"] in retrieved
                and span["text"] in retrieved[span["chunk_id"]].text
                for span in spans
            )
            retrieval_precision_scores.append(
                len(expected_ids.intersection(retrieved_ids)) / len(retrieved_ids)
                if retrieved_ids
                else 0.0
            )
            required_citation_cases += 1
            citation_ids = {citation.chunk_id for citation in answer.citations}
            complete_citation_cases += expected_ids.issubset(citation_ids)
        else:
            refusal_count += 1
            refusal_ok = (
                answer.insufficient_evidence
                and not answer.answer
                and not answer.citations
            )
            correct_refusal_count += refusal_ok
            unsupported_answer_count += not refusal_ok

        citation_results = []
        for citation in answer.citations:
            citation_count += 1
            citation_spans = [
                span
                for span in spans
                if span["source_url"] == citation.source_url
                and _matches_span(citation.chunk_id, citation.quote, span)
            ]
            correct = bool(citation_spans)
            correct_citation_count += correct
            citation_results.append(
                {
                    "chunk_id": citation.chunk_id,
                    "source_url": citation.source_url,
                    "correct": correct,
                }
            )

        if spans:
            selected_precision_scores.append(
                sum(result["correct"] for result in citation_results)
                / len(citation_results)
                if citation_results
                else 0.0
            )

        if spans and answer.answer and answer.citations:
            statements = re.split(r"(?<=[.!?])\s+", answer.answer.strip())
            grounded = all(
                any(
                    citation.chunk_id == span["chunk_id"]
                    and citation.source_url == span["source_url"]
                    and statement in citation.quote
                    for citation in answer.citations
                    for span in spans
                )
                for statement in statements
            )
            grounded_answer_count += grounded

        retrieved_chars = sum(len(chunk.text) for chunk in answer.retrieved_chunks)
        cost_proxy_tokens = math.ceil(
            (len(question["question"]) + retrieved_chars + len(answer.answer)) / 4
        )
        cost_proxy_total += cost_proxy_tokens
        result = {
            "id": question["id"],
            "query_class": question["query_class"],
            "expected_chunk_ids": sorted(expected_ids),
            "retrieved_chunk_ids": [chunk.chunk_id for chunk in answer.retrieved_chunks],
            "expected_source_urls": question["expected_source_urls"],
            "citations": citation_results,
            "insufficient_evidence": answer.insufficient_evidence,
            "expected_refusal": question["expected_refusal"],
            "latency_ms": round(latency_ms, 3),
            "cost_proxy_tokens": cost_proxy_tokens,
        }
        results.append(result)
        class_results[question["query_class"]].append(result)

    metrics = {
        "retrieval_hit_rate": _ratio(hit_count, answerable_count),
        "complete_evidence_rate": _ratio(complete_evidence_count, answerable_count),
        "precision_at_5": round(
            sum(selected_precision_scores) / len(selected_precision_scores), 4
        ) if selected_precision_scores else 1.0,
        "retrieval_precision_at_5": round(
            sum(retrieval_precision_scores) / len(retrieval_precision_scores), 4
        ) if retrieval_precision_scores else 1.0,
        "evidence_coverage": _ratio(found_span_count, expected_span_count),
        "citation_accuracy": _ratio(correct_citation_count, citation_count),
        "citation_completeness": _ratio(complete_citation_cases, required_citation_cases),
        "grounding_rate": _ratio(grounded_answer_count, answerable_count),
        "unsupported_answer_rate": _ratio(unsupported_answer_count, refusal_count),
        "refusal_correctness": _ratio(correct_refusal_count, refusal_count),
        "latency_ms_mean": round(sum(latency_values) / len(latency_values), 3),
        "latency_ms_p95": _percentile(latency_values, 0.95),
        "cost_proxy_tokens_total": cost_proxy_total,
        "cost_proxy_tokens_mean": round(cost_proxy_total / len(questions), 2),
    }

    minimum = thresholds["minimum"]
    maximum = thresholds["maximum"]
    threshold_results = {
        metric: {
            "operator": "minimum",
            "threshold": threshold,
            "actual": metrics[metric],
            "passed": metrics[metric] >= threshold,
        }
        for metric, threshold in minimum.items()
    }
    threshold_results.update(
        {
            metric: {
                "operator": "maximum",
                "threshold": threshold,
                "actual": metrics[metric],
                "passed": metrics[metric] <= threshold,
            }
            for metric, threshold in maximum.items()
        }
    )
    citation_accuracy_improvement = (
        metrics["citation_accuracy"] - baseline["citation_accuracy"]
    )
    threshold_results["citation_accuracy_improvement"] = {
        "operator": "minimum_improvement",
        "threshold": thresholds["minimum_improvement"]["citation_accuracy"],
        "actual": round(citation_accuracy_improvement, 4),
        "passed": (
            citation_accuracy_improvement
            >= thresholds["minimum_improvement"]["citation_accuracy"]
        ),
    }

    return {
        "schema_version": "1.0.0",
        "status": (
            "passed"
            if all(result["passed"] for result in threshold_results.values())
            else "failed"
        ),
        "dataset": {
            "document_count": len(corpus["documents"]),
            "chunk_count": sum(len(doc["chunks"]) for doc in corpus["documents"]),
            "question_count": len(questions),
            "query_class_counts": dict(sorted(Counter(
                question["query_class"] for question in questions
            ).items())),
            "source": "synthetic offline fixtures; no network or customer data",
        },
        "metric_definitions": {
            "retrieval_hit_rate": "Answerable questions retrieving at least one expected evidence chunk.",
            "complete_evidence_rate": "Answerable questions retrieving every expected evidence chunk.",
            "precision_at_5": "Macro precision of citation-selected evidence among the first five retrieved chunks for answerable questions.",
            "retrieval_precision_at_5": "Macro precision of expected evidence among the first five retrieved chunks for answerable questions.",
            "evidence_coverage": "Expected annotated evidence spans present in the retrieved chunk text.",
            "citation_accuracy": "Citations pointing to an expected chunk and containing an expected span.",
            "citation_completeness": "Answerable questions citing every expected evidence chunk.",
            "grounding_rate": "Answerable questions whose emitted statements occur in an annotated expected-evidence span cited by the answer.",
            "unsupported_answer_rate": "Expected-refusal questions that emitted an answer or citation.",
            "refusal_correctness": "Expected-refusal questions with no answer or citation and insufficient evidence set.",
            "latency_ms": "Local in-process request duration; diagnostic only and not a regression gate.",
            "cost_proxy_tokens": "ceil((query characters + retrieved text characters + answer characters) / 4); not a billed model cost.",
        },
        "metrics": metrics,
        "baseline_comparison": {
            "citation_accuracy_before": baseline["citation_accuracy"],
            "citation_accuracy_after": metrics["citation_accuracy"],
            "absolute_improvement": round(citation_accuracy_improvement, 4),
            "selection_policy_before": baseline["selection_policy"],
        },
        "thresholds": threshold_results,
        "by_query_class": {
            query_class: {
                "question_count": len(class_rows),
                "expected_refusal_count": sum(row["expected_refusal"] for row in class_rows),
                "retrieved_expected_count": sum(
                    bool(set(row["expected_chunk_ids"]).intersection(row["retrieved_chunk_ids"]))
                    for row in class_rows
                    if row["expected_chunk_ids"]
                ),
            }
            for query_class, class_rows in sorted(class_results.items())
        },
        "questions": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the JSON report to this path")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero when a configured quality threshold fails",
    )
    args = parser.parse_args(argv)
    report = asyncio.run(evaluate_corpus())
    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
        print(f"Wrote RAG evaluation report to {args.output}")
    else:
        print(serialized, end="")

    if args.check and report["status"] != "passed":
        print("RAG evaluation quality thresholds failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
