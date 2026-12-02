"""Grounded, extractive answer generation for the RAG knowledge core."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Literal

from bintu.rag.observability import (
    RagAnswerObservability,
    RagAnswerObserver,
)
from bintu.rag.retrieval import RagRetrievalService, RetrievedChunk

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "do",
        "for",
        "how",
        "i",
        "in",
        "is",
        "of",
        "on",
        "the",
        "to",
        "what",
        "with",
    }
)


@dataclass(frozen=True)
class RagCitation:
    """A chunk-level citation attached to a grounded answer."""

    chunk_id: str
    revision_id: str
    document_id: str
    source_url: str
    final_url: str | None
    heading_path: tuple[str, ...]
    char_start: int | None = None
    char_end: int | None = None
    quote: str = ""
    citation_origin: Literal["stored_offsets", "bounded_excerpt"] = "stored_offsets"


@dataclass(frozen=True)
class RagAnswer:
    """A grounded answer and the evidence used to produce it."""

    answer: str
    citations: tuple[RagCitation, ...]
    retrieved_chunks: tuple[RetrievedChunk, ...]
    insufficient_evidence: bool
    abstention_reason: str | None = None


class RagAnswerService:
    """Produces extractive answers strictly from retrieved evidence."""

    def __init__(
        self,
        retrieval_service: RagRetrievalService,
        *,
        observer: RagAnswerObserver | None = None,
    ) -> None:
        self._retrieval_service = retrieval_service
        self._observer = observer

    async def answer(
        self,
        *,
        query: str,
        limit: int = 5,
        access_labels: tuple[str, ...] = (),
        owner_identity: str | None = None,
        document_id: str | None = None,
        mode: str = "question",
    ) -> RagAnswer:
        started_at = time.perf_counter()

        chunks = await self._retrieval_service.search(
            query=query,
            limit=limit,
            access_labels=access_labels,
            owner_identity=owner_identity,
            document_id=document_id,
        )

        if not chunks:
            answer = RagAnswer(
                answer="",
                citations=(),
                retrieved_chunks=(),
                insufficient_evidence=True,
                abstention_reason="no_chunks",
            )
            self._record(
                query=query,
                answer=answer,
                selected_evidence_count=0,
                access_labels=access_labels,
                owner_identity=owner_identity,
                started_at=started_at,
            )
            return answer

        if mode == "summary":
            summary_chunks = tuple(
                chunk for chunk in chunks[:limit] if chunk.text.strip()
            )
            citations: list[RagCitation] = []
            seen_citation_chunks: set[str] = set()
            for chunk in summary_chunks:
                citation = self._to_citation(chunk)
                if not any(
                    statement in citation.quote
                    for statement in self._candidate_statements(chunk.text)
                ):
                    continue
                if chunk.chunk_id in seen_citation_chunks:
                    continue
                seen_citation_chunks.add(chunk.chunk_id)
                citations.append(citation)
            answer = RagAnswer(
                answer=" ".join(
                    chunk.text.strip()
                    for chunk in summary_chunks
                ),
                citations=tuple(citations),
                retrieved_chunks=tuple(chunks),
                insufficient_evidence=False,
            )
            self._record(
                query=query,
                answer=answer,
                selected_evidence_count=len(summary_chunks),
                access_labels=access_labels,
                owner_identity=owner_identity,
                started_at=started_at,
            )
            return answer

        evidence = self._select_evidence(chunks, query)

        if not evidence:
            answer = RagAnswer(
                answer="",
                citations=(),
                retrieved_chunks=tuple(chunks),
                insufficient_evidence=True,
                abstention_reason="below_term_threshold",
            )
            self._record(
                query=query,
                answer=answer,
                selected_evidence_count=len(evidence),
                access_labels=access_labels,
                owner_identity=owner_identity,
                started_at=started_at,
            )
            return answer

        citations: list[RagCitation] = []
        seen_citation_chunks: set[str] = set()
        for chunk, _, _ in evidence:
            if chunk.chunk_id in seen_citation_chunks:
                continue
            seen_citation_chunks.add(chunk.chunk_id)
            citations.append(self._to_citation(chunk))

        answer = RagAnswer(
            answer=" ".join(statement for _, statement, _ in evidence),
            citations=tuple(citations),
            retrieved_chunks=tuple(chunks),
            insufficient_evidence=False,
        )
        self._record(
            query=query,
            answer=answer,
            selected_evidence_count=len(evidence),
            access_labels=access_labels,
            owner_identity=owner_identity,
            started_at=started_at,
        )
        return answer

    def _score_candidates(
        self,
        chunks: tuple[RetrievedChunk, ...],
        query_terms: frozenset[str],
    ) -> list[tuple[int, int, int, RetrievedChunk, str]]:
        candidates: list[tuple[int, int, int, RetrievedChunk, str]] = []
        seen_statements: set[str] = set()

        for chunk_index, chunk in enumerate(chunks):
            heading_terms = self._terms(" ".join(chunk.heading_path))
            for statement_index, statement in enumerate(
                self._candidate_statements(chunk.text)
            ):
                normalized = statement.casefold()
                if normalized in seen_statements:
                    continue
                if statement not in self._to_citation(chunk).quote:
                    continue

                statement_terms = self._terms(statement)
                matched_terms = query_terms & (statement_terms | heading_terms)
                score = len(matched_terms)

                seen_statements.add(normalized)
                candidates.append(
                    (
                        -score,
                        chunk_index,
                        statement_index,
                        chunk,
                        statement,
                    )
                )

        return candidates

    def _select_evidence(
        self,
        chunks: tuple[RetrievedChunk, ...],
        query: str,
    ) -> list[tuple[RetrievedChunk, str, int]]:
        selected: list[tuple[RetrievedChunk, str, int]] = []
        selected_statements: set[str] = set()

        for clause_terms in self._query_clauses(query):
            matching = [
                candidate
                for candidate in self._score_candidates(chunks, clause_terms)
                if -candidate[0] >= self._min_matches_required(clause_terms)
            ]
            if not matching:
                continue

            matching.sort()
            strongest = matching[0]
            _, _, _, chunk, statement = strongest
            normalized = statement.casefold()
            if normalized in selected_statements:
                continue

            selected_statements.add(normalized)
            selected.append((chunk, statement, len(selected)))

            if len(selected) == 3:
                break

        return selected

    @staticmethod
    def _min_matches_required(query_terms: frozenset[str]) -> int:
        return 2 if len(query_terms) >= 3 else 1

    def _candidate_statements(self, text: str) -> list[str]:
        statements: list[str] = []

        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            statements.append(stripped)

        return statements

    def _query_terms(self, query: str) -> frozenset[str]:
        return frozenset(
            term
            for term in self._terms(query)
            if term not in _STOPWORDS
        )

    def _query_clauses(self, query: str) -> tuple[frozenset[str], ...]:
        separators = r"[,;]|\b(?:and|or|versus|vs\.?)\b"
        if re.match(r"\s*(?:compare|comparing)\b", query, re.IGNORECASE):
            separators += r"|\bwith\b"

        return tuple(
            terms
            for clause in re.split(separators, query, flags=re.IGNORECASE)
            if (terms := self._query_terms(clause))
        )

    def _terms(self, text: str) -> frozenset[str]:
        return frozenset(
            self._normalize_term(term)
            for term in re.findall(r"\w+", text)
            if term
        )

    def _normalize_term(self, term: str) -> str:
        normalized = term.casefold()

        if normalized.endswith("ies") and len(normalized) > 4:
            normalized = normalized[:-3] + "y"
        elif normalized.endswith("es") and len(normalized) > 4:
            normalized = normalized[:-2]
        elif normalized.endswith("s") and not normalized.endswith("ss"):
            normalized = normalized[:-1]

        for suffix in ("ation", "tion", "ing", "ed", "ate"):
            if normalized.endswith(suffix) and len(normalized) > len(
                suffix
            ) + 2:
                normalized = normalized[: -len(suffix)]
                break

        return normalized

    def _to_citation(self, chunk: RetrievedChunk) -> RagCitation:
        char_start = chunk.char_start
        char_end = chunk.char_end

        if (
            chunk.citation_origin == "exact_source_span"
            and isinstance(char_start, int)
            and isinstance(char_end, int)
            and char_start >= 0
            and char_end > char_start
            and chunk.quote
        ):
            citation_origin = "exact_source_span"
            quote = chunk.quote
        elif chunk.citation_origin == "chunk_evidence":
            citation_origin = "chunk_evidence"
            quote = chunk.text
        else:
            citation_origin = "bounded_excerpt"
            char_start = 0
            char_end = min(len(chunk.text), 240)
            quote = chunk.text[:char_end]

        return RagCitation(
            chunk_id=chunk.chunk_id,
            revision_id=chunk.revision_id,
            document_id=chunk.document_id,
            source_url=chunk.source_url,
            final_url=chunk.final_url,
            heading_path=chunk.heading_path,
            char_start=char_start,
            char_end=char_end,
            quote=quote,
            citation_origin=citation_origin,
        )

    def _record(
        self,
        *,
        query: str,
        answer: RagAnswer,
        selected_evidence_count: int,
        access_labels: tuple[str, ...],
        owner_identity: str | None,
        started_at: float,
    ) -> None:
        if self._observer is None:
            return

        latency_ms = (time.perf_counter() - started_at) * 1000
        query_terms = self._query_terms(query)
        candidates = self._score_candidates(
            answer.retrieved_chunks,
            query_terms,
        )
        max_statement_matches = max(
            (-candidate[0] for candidate in candidates),
            default=0,
        )

        if not answer.insufficient_evidence:
            abstention_reason: str | None = None
        elif not answer.retrieved_chunks:
            abstention_reason = "no_chunks"
        else:
            abstention_reason = "below_term_threshold"

        self._observer.record_answer(
            RagAnswerObservability(
                query_length=len(query.strip()),
                retrieved_chunk_count=len(answer.retrieved_chunks),
                selected_evidence_count=selected_evidence_count,
                citation_count=len(answer.citations),
                insufficient_evidence=answer.insufficient_evidence,
                latency_ms=latency_ms,
                retrieved_chunk_ids=tuple(
                    chunk.chunk_id
                    for chunk in answer.retrieved_chunks
                ),
                citation_chunk_ids=tuple(
                    citation.chunk_id
                    for citation in answer.citations
                ),
                access_label_count=len(access_labels),
                has_owner_identity=owner_identity is not None,
                query_term_count=len(query_terms),
                min_matches_required=self._min_matches_required(query_terms),
                max_statement_matches=max_statement_matches,
                abstention_reason=abstention_reason,
            )
        )
