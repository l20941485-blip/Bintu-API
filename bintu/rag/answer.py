"""Grounded, extractive answer generation for the RAG knowledge core."""

from __future__ import annotations

import asyncio
import inspect
import math
import re
import time
from dataclasses import dataclass
from typing import ClassVar, Literal

from bintu.access.models import AccessContext
from bintu.rag import rerank
from bintu.rag.citation_verification import verify_citation

VerificationStatus = Literal[
    "verified",
    "source_unavailable",
    "unverified",
]
from bintu.extraction.fences import fence_blocks
from bintu.rag.observability import (
    RagAnswerObservability,
    RagAnswerObserver,
)
from bintu.rag.repositories import RevisionSourceRepository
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
        "which",
        "with",
        "who", "why", "where", "when", "from", "it", "he", "she",
        "they", "hi", "her", "wa", "were", "be", "been", "thi",
        "this", "that", "there", "did",
    }
)


_AUXILIARY_QUERY_WORDS = frozenset(
    {
        "can", "could", "did", "do", "does", "had", "has", "have",
        "is", "are", "was", "were", "will", "would", "should",
        "about", "me", "my", "show", "give", "summarize", "explain",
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
    citation_origin: Literal["exact_source_span", "chunk_evidence", "bounded_excerpt"] = "chunk_evidence"
    verification_status: VerificationStatus = "unverified"
    chunk_char_start: int | None = None
    chunk_char_end: int | None = None


@dataclass(frozen=True)
class RagAnswer:
    """A grounded answer and the evidence used to produce it."""

    answer: str
    citations: tuple[RagCitation, ...]
    retrieved_chunks: tuple[RetrievedChunk, ...]
    insufficient_evidence: bool
    abstention_reason: str | None = None
    related_passages: tuple[RagCitation, ...] = ()
    confidence: str | None = None
    evidence_score: float | None = None


_GENERIC_QUERY_WORDS = frozenset(
    {
        "page", "one", "say", "tell", "mention", "document", "file",
        "paper", "section", "passage", "without",
    }
)


_MIN_CONTENT_COVERAGE = 0.5
_RERANK_POOL_MAX = 40

_EXCLUSION_RE = re.compile(
    r"\b(?:besides|other than|apart from|aside from|except(?: for)?)\s+(\w[\w-]*)",
    re.IGNORECASE,
)
_ASKED_NOUN_RE = re.compile(
    r"^\s*(?:which|what)\s+(?:other\s+|else\s+)?(\w+)", re.IGNORECASE
)

# Question-form words with no topical meaning; excluded from the coverage
# denominator so they cannot cause an otherwise supported answer to abstain.
_QUESTION_SCAFFOLD_WORDS = frozenset(
    {"again", "being", "frequently", "try", "summarize", "summarise",
     "sentence", "work", "works", "working",
     "easily", "easier", "harder", "central", "claim", "claims"}
)

_ATTRIBUTION_RE = re.compile(
    r"\b(?:according to|as (?:defined|described|stated|reported|argued) by)\s+"
    r"(?:the\s+)?[\w.&'-]+(?:\s+(?-i:[A-Z][\w.&'-]*))*",
    re.IGNORECASE,
)

_WHY_HOW_RE = re.compile(r"\s*(?:why|how)\b", re.IGNORECASE)
_COMPARISON_TAIL_RE = re.compile(r"\bthan\b[^?.;]*", re.IGNORECASE)

_OVERVIEW_QUERY_RE = re.compile(
    r"\b(?:central|main|key|core|primary)\s+"
    r"(?:claim|contribution|idea|finding|argument|point|innovation|message)s?\b"
    r"|\bwhat\s+(?:is|does)\s+(?:this|the)\s+"
    r"(?:paper|document|article|report|study)\b",
    re.IGNORECASE,
)
_OVERVIEW_SECTION_RE = re.compile(
    r"\b(?:abstract|introduction|summary|conclusions?|overview|main messages?)\b",
    re.IGNORECASE,
)
_OVERVIEW_SECTION_RANKS = (
    ("abstract", 0),
    ("executive summary", 1),
    ("main messages", 1),
    ("key messages", 1),
    ("summary", 2),
    ("overview", 2),
    ("introduction", 3),
    ("conclusion", 4),
)
_OVERVIEW_WORDS = ["central", "main", "key", "core", "primary", "claim", "claims", "contribution", "contributions", "idea", "finding", "findings", "argument", "point", "innovation", "message", "paper", "document", "article", "report", "study", "research", "introduced", "introduce", "summarize", "summarise", "summary", "sentence", "one"]
_CLAIM_CUE_RE = re.compile(
    r"\b(?:we\s+(?:propose|present|introduce|show|argue|find|develop)|"
    r"this\s+(?:paper|report|study|article)|our\s+(?:model|method|approach|"
    r"results?|findings?)|the\s+goal\s+of)\b",
    re.IGNORECASE,
)

_DEICTIC_RE = re.compile(
    r"\b(?:it|its|this|that|these|those|they|them)\b", re.IGNORECASE
)
_QUALIFIER_WORDS = frozenset({"second", "third", "secondary", "additional"})
_QUALIFIER_EQUIVALENTS = frozenset(
    {"second", "third", "secondary", "additional", "another", "separate",
     "other", "two", "2", "dual"}
)
_QUALIFIER_PHRASES = re.compile(
    r"\b(?:multi|two)[-\s]?factor\b|\b(?:2fa|mfa)\b", re.IGNORECASE
)

_QUANTITY_QUERY_TERMS = frozenset(
    {"maximum", "max", "minimum", "min", "limit", "size", "many", "much", "quota"}
)
_NAME_ORIGIN_TRIGGERS = frozenset(
    {"come", "came", "origin", "originat", "derive", "deriv", "etymology"}
)
_NAME_CUE_WORDS = (
    "name", "named", "names", "called", "call", "etymology", "etymologies",
    "derive", "derives", "derived", "origin", "originate", "originated",
    "dubbed", "titled", "namesake",
)
_NUMBER_WORDS = frozenset(
    {
        "two", "three", "four", "five", "six", "seven", "eight", "nine",
        "ten", "twelve", "twenty", "fifty", "hundred", "thousand", "million",
        "unlimited",
    }
)


class RagAnswerService:
    """Produces extractive answers strictly from retrieved evidence."""

    def __init__(
        self,
        retrieval_service: RagRetrievalService,
        *,
        observer: RagAnswerObserver | None = None,
        revision_source_repository: RevisionSourceRepository | None = None,
    ) -> None:
        self._retrieval_service = retrieval_service
        self._observer = observer
        self._revision_source_repository = revision_source_repository

    def _focus_query(self, query: str) -> str:
        content = self._content_terms(self._query_terms(query))
        words = re.findall(r"[A-Za-z0-9][\w.-]*", query)
        kept = [w for w in words if self._terms(w) & content]
        return " ".join(kept)

    async def _search_chunks(
        self, search_method, parameters, query, limit, access_context, document_id
    ):
        if "access_context" in parameters:
            return await search_method(
                query=query,
                limit=limit,
                access_context=access_context,
                document_id=document_id,
            )
        if "owner_identity" in parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters.values()
        ):
            return await search_method(
                query=query,
                limit=limit,
                access_labels=access_context.permitted_access_labels,
                owner_identity=access_context.user_id or None,
                document_id=document_id,
            )
        return await search_method(
            query=query, limit=limit, document_id=document_id
        )

    async def answer(
        self,
        *,
        query: str,
        limit: int = 5,
        access_context: AccessContext | None = None,
        document_id: str | None = None,
        mode: str = "question",
        access_labels: tuple[str, ...] | list[str] | None = None,
        owner_identity: str | None = None,
    ) -> RagAnswer:
        if access_context is None:
            access_context = AccessContext(
                user_id=owner_identity or "",
                organization_id=None,
                role="personal" if owner_identity else "public",
                permitted_collection_ids=(),
                permitted_access_labels=tuple(access_labels or ()),
            )
        started_at = time.perf_counter()

        import os as _os
        fetch_limit = limit
        if rerank.rerank_enabled() and mode == "question":
            fetch_limit = max(
                limit, int(_os.environ.get("RAG_RERANK_FETCH", "24"))
            )

        search_method = self._retrieval_service.search
        parameters = inspect.signature(search_method).parameters
        if "access_context" in parameters:
            chunks = await search_method(
                query=query,
                limit=fetch_limit,
                access_context=access_context,
                document_id=document_id,
            )
        elif "owner_identity" in parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters.values()
        ):
            chunks = await search_method(
                query=query,
                limit=fetch_limit,
                access_labels=access_context.permitted_access_labels,
                owner_identity=access_context.user_id or None,
                document_id=document_id,
            )
        else:
            chunks = await search_method(
                query=query,
                limit=fetch_limit,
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
                access_context=access_context,
                selected_evidence_count=0,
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
                citation = await self._to_citation(chunk, access_context=access_context)
                if citation is None:
                    continue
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
                access_context=access_context,
                selected_evidence_count=len(summary_chunks),
                started_at=started_at,
            )
            return answer

        if document_id is None and self._is_ambiguous_reference(query):
            answer = RagAnswer(
                answer="",
                citations=(),
                retrieved_chunks=tuple(chunks),
                insufficient_evidence=True,
                abstention_reason="ambiguous_reference",
            )
            self._record(
                query=query,
                answer=answer,
                access_context=access_context,
                selected_evidence_count=0,
                started_at=started_at,
            )
            return answer

        evidence = self._overview_fallback(chunks, query)
        if (
            not evidence
            and document_id is not None
            and _OVERVIEW_QUERY_RE.search(query)
        ):
            for extra_query in (
                "abstract we propose present introduce",
                "executive summary main messages key findings",
            ):
                try:
                    extra = await search_method(
                        query=extra_query,
                        limit=limit,
                        access_labels=access_context.permitted_access_labels,
                        owner_identity=access_context.user_id or None,
                        document_id=document_id,
                    )
                except TypeError:
                    extra = await search_method(
                        query=extra_query, limit=limit, document_id=document_id
                    )
                evidence = self._overview_fallback(tuple(extra), query)
                if evidence:
                    known = {chunk.chunk_id for chunk in chunks}
                    chunks = (
                        *chunks,
                        *(c for c in extra if c.chunk_id not in known),
                    )
                    break
        if not evidence:
            evidence = await asyncio.to_thread(self._select_evidence, chunks, query)
        if not evidence and document_id is not None:
            focus = self._focus_query(query)
            if focus and focus != query:
                extra = await self._search_chunks(
                    search_method, parameters, focus, limit,
                    access_context, document_id,
                )
                known = {chunk.chunk_id for chunk in chunks}
                new = tuple(c for c in extra if c.chunk_id not in known)
                if new:
                    merged = (*chunks, *new)
                    evidence = await asyncio.to_thread(self._select_evidence, merged, query)
                    if evidence:
                        chunks = merged

        if not evidence:
            related = await self._related_passages(
                chunks, query, access_context=access_context
            )
            answer = RagAnswer(
                answer="",
                citations=(),
                retrieved_chunks=tuple(chunks),
                insufficient_evidence=True,
                abstention_reason="below_term_threshold",
                related_passages=related,
            )
            self._record(
                query=query,
                answer=answer,
                access_context=access_context,
                selected_evidence_count=len(evidence),
                started_at=started_at,
            )
            return answer

        if (
            not self._qualifiers_satisfied(query, evidence)
            or self._asks_unstated_preference(query, chunks)
        ):
            answer = RagAnswer(
                answer="",
                citations=(),
                retrieved_chunks=tuple(chunks),
                insufficient_evidence=True,
                abstention_reason="not_entailed",
            )
            self._record(
                query=query,
                answer=answer,
                access_context=access_context,
                selected_evidence_count=len(evidence),
                started_at=started_at,
            )
            return answer

        citations: list[RagCitation] = []
        seen_citation_chunks: set[str] = set()
        statements_by_chunk: dict[str, list[str]] = {}
        for chunk, statement, _ in evidence:
            statements_by_chunk.setdefault(chunk.chunk_id, []).append(statement)
        for chunk, _, _ in evidence:
            if chunk.chunk_id in seen_citation_chunks:
                continue
            seen_citation_chunks.add(chunk.chunk_id)
            citation = await self._to_citation(
                chunk,
                access_context=access_context,
                statements=tuple(statements_by_chunk[chunk.chunk_id]),
            )
            if citation is None:
                continue
            citations.append(citation)

        if not citations:
            answer = RagAnswer(
                answer="",
                citations=(),
                retrieved_chunks=tuple(chunks),
                insufficient_evidence=True,
                abstention_reason="no_verified_citation",
            )
            self._record(
                query=query,
                answer=answer,
                access_context=access_context,
                selected_evidence_count=len(evidence),
                started_at=started_at,
            )
            return answer

        evidence_score = None
        confidence = None
        if rerank.rerank_enabled():
            try:
                evidence_score = await asyncio.to_thread(
                    self._evidence_score, query, evidence
                )
                confidence = rerank.confidence_label(evidence_score)
            except Exception:
                import logging
                logging.getLogger(__name__).exception("rerank scoring failed")
                evidence_score = None
                confidence = None
        answer = RagAnswer(
            answer=" ".join(
            " ".join(statement.split()) for _, statement, _ in evidence
        ),
            citations=tuple(citations),
            retrieved_chunks=tuple(chunks),
            insufficient_evidence=False,
            confidence=confidence,
            evidence_score=evidence_score,
        )
        self._record(
            query=query,
            answer=answer,
            access_context=access_context,
            selected_evidence_count=len(evidence),
            started_at=started_at,
        )
        return answer

    @staticmethod
    def _rerank_text(chunk, statement: str) -> str:
        prefix = " > ".join(chunk.heading_path[-2:]) + ": " if chunk.heading_path else ""
        return prefix + statement

    def _rerank_order(self, query, matching):
        pool = matching[:_RERANK_POOL_MAX]
        if not pool:
            return []
        base = rerank.score_passages(
            query, [self._rerank_text(c[3], c[4]) for c in pool]
        )
        scored = [
            (round(s + rerank.answer_type_bonus(query, c[4]), 4), i, c)
            for i, (s, c) in enumerate(zip(base, pool, strict=True))
        ]
        scored = [t for t in scored if t[0] >= rerank.low_threshold()]
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [c for _, _, c in scored]

    def _evidence_score(self, query, evidence) -> float:
        base = rerank.score_passages(
            query, [self._rerank_text(c, s) for c, s, _ in evidence]
        )
        return max(
            b + rerank.answer_type_bonus(query, s)
            for b, (_, s, _) in zip(base, evidence, strict=True)
        )

    _MAX_RELATED_PASSAGES = 2

    async def _related_passages(
        self,
        chunks: tuple[RetrievedChunk, ...],
        query: str,
        *,
        access_context: AccessContext,
    ) -> tuple[RagCitation, ...]:
        query_terms = self._query_terms(query)
        content_terms = self._content_terms(query_terms)
        if not content_terms:
            return ()
        entities = self._entity_terms(query) & query_terms
        min_count = 1 if entities else min(2, len(content_terms))
        candidates = [
            c
            for c in self._score_candidates(chunks, query_terms)
            if self._content_match_count(c, content_terms) >= min_count
            and self._has_entity_terms(c[4], self._candidate_path(c), entities)
            and not self._is_low_information(c[4])
        ]
        candidates.sort(
            key=lambda c: (
                -self._content_match_count(c, content_terms),
                c[1],
                c[2],
            )
        )
        passages: list[RagCitation] = []
        seen: set[str] = set()
        for _, _, _, chunk, statement in candidates:
            if chunk.chunk_id in seen:
                continue
            citation = await self._to_citation(
                chunk, access_context=access_context, statements=(statement,)
            )
            if citation is None:
                continue
            seen.add(chunk.chunk_id)
            passages.append(citation)
            if len(passages) >= self._MAX_RELATED_PASSAGES:
                break
        return tuple(passages)

    def _qualifiers_satisfied(
        self,
        query: str,
        evidence: list[tuple[RetrievedChunk, str, int]],
    ) -> bool:
        qualifiers = self._terms(query) & {
            self._normalize_term(w) for w in _QUALIFIER_WORDS
        }
        if not qualifiers:
            return True
        accepted = {self._normalize_term(w) for w in _QUALIFIER_EQUIVALENTS}
        evidence_terms: set[str] = set()
        for chunk, statement, _ in evidence:
            evidence_terms |= self._terms(statement)
            evidence_terms |= self._terms(" ".join(chunk.heading_path))
        if evidence_terms & accepted:
            return True
        return any(_QUALIFIER_PHRASES.search(s) for _, s, _ in evidence)

    _PROBLEM_QUERY_RE = re.compile(
        r"\b(?:why|problems?|harder|challenges?|limitations?|drawbacks?|"
        r"difficult\w*|obstacles?)\b",
        re.IGNORECASE,
    )

    @classmethod
    def _problem_cue_bonus(cls, query: str, statement: str) -> int:
        if not cls._PROBLEM_QUERY_RE.search(query):
            return 0
        if cls._PROBLEM_STRONG_RE.search(statement):
            return 2
        if cls._PROBLEM_CUE_RE.search(statement):
            return 1
        return 0

    _PROBLEM_STRONG_RE = re.compile(
        r"\b(?:because of|harder|precludes?|constraint|bottleneck|"
        r"drawbacks?|limitations?)\b",
        re.IGNORECASE,
    )
    _PROBLEM_CUE_RE = re.compile(
        r"\b(?:because of|due to|constraint|precludes?|bottleneck|harder|recurren\w*|"
        r"difficult|challenges?|limitations?|drawbacks?|however|"
        r"sequential|parallel\w*)\b",
        re.IGNORECASE,
    )

    def _score_candidates(
        self,
        chunks: tuple[RetrievedChunk, ...],
        query_terms: frozenset[str],
    ) -> list[tuple[int, int, int, RetrievedChunk, str]]:
        candidates: list[tuple[int, int, int, RetrievedChunk, str]] = []
        seen_statements: set[tuple[str, str]] = set()
        problem_mode = bool(
            query_terms
            & {
                self._normalize_term(w)
                for w in (
                    "problem", "problems", "harder", "challenge", "challenges",
                    "limitation", "limitations", "difficult", "drawback",
                    "drawbacks", "obstacle", "obstacles", "why",
                )
            }
        )

        for chunk_index, chunk in enumerate(chunks):
            if self._is_reference_section(chunk.heading_path):
                continue
            heading_terms = self._terms(" ".join(chunk.heading_path))
            for statement_index, statement in enumerate(
                self._candidate_statements(chunk.text)
            ):
                if self._looks_like_title(statement):
                    continue
                normalized = self._normalize_statement(statement)
                statement_key = (chunk.chunk_id, normalized)
                if statement_key in seen_statements:
                    continue
                citation_quote = (
                    chunk.quote
                    if chunk.citation_origin == "exact_source_span" and chunk.quote
                    else chunk.text
                )
                if statement not in citation_quote:
                    continue

                statement_terms = self._terms(statement)
                matched_terms = query_terms & (
                    statement_terms
                    | heading_terms
                    | self._group_terms(chunk.text, statement)
                )
                score = len(matched_terms)
                if problem_mode:
                    if self._PROBLEM_STRONG_RE.search(statement):
                        score += 5
                    elif self._PROBLEM_CUE_RE.search(statement):
                        score += 2

                seen_statements.add(statement_key)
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

    @staticmethod
    def _overview_rank(heading_path: tuple[str, ...]) -> int | None:
        path = " ".join(heading_path).lower()
        ranks = [rank for key, rank in _OVERVIEW_SECTION_RANKS if key in path]
        return min(ranks) if ranks else None

    def _overview_fallback(
        self, chunks: tuple[RetrievedChunk, ...], query: str
    ) -> list[tuple[RetrievedChunk, str, int]]:
        if not _OVERVIEW_QUERY_RE.search(query):
            return []
        skip = {self._normalize_term(w) for w in _OVERVIEW_WORDS}
        topic = frozenset(
            self._content_terms(self._query_terms(query)) - skip
        )
        best: tuple[tuple[int, int], RetrievedChunk, str] | None = None
        for index, chunk in enumerate(chunks):
            rank = self._overview_rank(chunk.heading_path)
            if rank is None:
                continue
            if topic and not (
                topic & self._terms(" ".join((*chunk.heading_path, chunk.text)))
            ):
                continue
            for statement in self._candidate_statements(chunk.text):
                if len(statement.split()) < 8:
                    continue
                if statement.rstrip().endswith("?"):
                    continue
                if self._is_low_information(statement):
                    continue
                if not _CLAIM_CUE_RE.search(statement):
                    continue
                if best is None or (rank, index) < best[0]:
                    best = ((rank, index), chunk, statement)
                break
        return [(best[1], best[2], 0)] if best else []

    def _select_evidence(
        self,
        chunks: tuple[RetrievedChunk, ...],
        query: str,
    ) -> list[tuple[RetrievedChunk, str, int]]:
        clauses = self._query_clauses(query)
        if not clauses:
            return []
        why_called = bool(
            re.search(r"\bwhy\b.*\b(?:called|named)\b", query, re.IGNORECASE)
        )

        statements_by_chunk = [
            self._candidate_statements(chunk.text) for chunk in chunks
        ]
        selected_statements: set[str] = set()
        selected: list[tuple[RetrievedChunk, str, int]] = []
        selected_keys: list[tuple[int, int]] = []

        def add(chunk_index: int, statement_index: int) -> bool:
            if not 0 <= chunk_index < len(chunks):
                return False
            statements = statements_by_chunk[chunk_index]
            if not 0 <= statement_index < len(statements):
                return False

            chunk = chunks[chunk_index]
            statement = statements[statement_index]
            normalized = self._normalize_statement(statement)
            if normalized in selected_statements:
                return False

            selected_statements.add(normalized)
            selected.append((chunk, statement, len(selected)))
            selected_keys.append((chunk_index, statement_index))
            return True

        excluded, asked_noun = self._exclusion_terms(query)
        # Represent every meaningful query clause with its strongest
        # informative statement.
        for clause_terms in clauses:
            distinctive = self._distinctive_terms(clause_terms)
            clause_entities = self._entity_terms(query) & clause_terms
            content_terms = self._content_terms(clause_terms)
            if not content_terms:
                continue
            required_matches = min(
                self._min_matches_required(clause_terms), len(content_terms)
            )
            if len(content_terms) == 2 and re.match(
                r"\s*(?:who|whom|when|where|what|which)\b", query, re.IGNORECASE
            ):
                # A short who/when/where/what/which question needs both terms; one shared
                # term (e.g. only "Python") must not answer "Who created Python?".
                required_matches = 2
            clause_candidates = self._score_candidates(chunks, clause_terms)
            weights = self._term_weights(clause_terms, clause_candidates)
            def coverage_ok(
                candidate,
                content_terms=content_terms,
                required_matches=required_matches,
                clause_entities=clause_entities,
            ) -> bool:
                matched = self._content_match_count(candidate, content_terms)
                if matched >= required_matches and matched >= (
                    _MIN_CONTENT_COVERAGE * len(content_terms)
                ):
                    return True
                if self._problem_cue_bonus(query, candidate[4]) > 0:
                    return matched >= (1 if clause_entities else 2)
                return False

            matching = [
                candidate
                for candidate in clause_candidates
                if coverage_ok(candidate)
                and self._has_distinctive_match(
                    candidate[4], self._candidate_path(candidate), content_terms
                )
                and not self._is_low_information(candidate[4])
                and not candidate[4].rstrip().endswith("?")
                and self._satisfies_quantity(candidate[4], clause_terms)
                and self._satisfies_agent(query, candidate[4])
                and self._respects_exclusion(
                    candidate[4], excluded, asked_noun
                )
                and self._measure_compatible(
                    candidate[3].text, candidate[4], clause_terms
                )
                and self._satisfies_naming(
                    candidate[4], self._candidate_path(candidate), clause_terms, why_called
                )
                and self._has_entity_terms(
                    candidate[4],
                    self._candidate_path(candidate),
                    clause_entities,
                    candidate[3].text,
                )
                and (
                    len(clause_terms) < 4
                    or self._has_distinctive_match(
                        candidate[4],
                        self._candidate_path(candidate),
                        distinctive,
                    )
                )
            ]
            prose_matching = [
                c for c in matching if not c[4].rstrip().endswith(":")
            ]
            colon_matching = [
                c for c in matching if c[4].rstrip().endswith(":")
            ]
            colon_floor = max(required_matches, 2)
            if prose_matching:
                best_prose = max(
                    self._content_match_count(c, content_terms)
                    for c in prose_matching
                )
                colon_floor = max(colon_floor, best_prose + 1)
            matching = prose_matching + [
                c
                for c in colon_matching
                if self._content_match_count(c, content_terms) >= colon_floor
            ]
            if not matching:
                continue

            matching.sort(
                key=lambda c: (
                    -self._quantity_digit_bonus(query, c[4]),
                    -self._row_label_bonus(c[4], content_terms),
                    -self._problem_cue_bonus(query, c[4]),
                    -self._weighted_score(c, clause_terms, weights),
                    c[1],
                    c[2],
                )
            )
            if rerank.rerank_enabled():
                try:
                    reranked = self._rerank_order(query, matching)
                except Exception:
                    import logging
                    logging.getLogger(__name__).exception("rerank failed")
                    reranked = None
                if reranked is not None:
                    matching = reranked
                    if not matching:
                        continue
            per_clause = (
                3
                if re.match(r"\s*(?:explain|describe)\b", query, re.IGNORECASE)
                else 1
            )
            added_here = 0
            for candidate in matching:
                _, chunk_index, statement_index, _, _ = candidate
                if add(chunk_index, statement_index):
                    added_here += 1
                    if added_here >= per_clause:
                        break

            if len(selected) >= 5:
                break

        if not selected:
            return []

        # Complete procedural explanations by retaining nearby informative
        # statements from the same chunk. This prevents a lead-in such as
        # "The try statement works as follows." from appearing without the
        # workflow that follows it.
        query_terms = self._query_terms(query)
        primary_positions = tuple(selected_keys)

        for chunk_index, statement_index in primary_positions:
            statements = statements_by_chunk[chunk_index]

            if statement_index == 0 or not self._is_procedural_lead_in(
                statements[statement_index - 1]
            ):
                continue

            following = statement_index + 1
            while following < len(statements) and len(selected) < 5:
                neighbor = statements[following]
                if not self._is_low_information(neighbor) and not neighbor.rstrip().endswith(":"):
                    add(chunk_index, following)
                following += 1

        # A statement that opens with a pronoun depends on the sentence before
        # it for its subject, so keep a short run of such followers.
        for chunk_index, statement_index in primary_positions:
            statements = statements_by_chunk[chunk_index]
            following = statement_index + 1
            added = 0
            while (
                following < len(statements)
                and added < 2
                and len(selected) < 5
                and self._LEADING_PRONOUN_RE.match(statements[following].strip())
                and not self._is_low_information(statements[following])
            ):
                if add(chunk_index, following):
                    added += 1
                following += 1

        if re.match(r"\s*why\b", query, re.IGNORECASE):
            for chunk_index, statement_index in primary_positions:
                if statement_index == 0 or len(selected) >= 5:
                    continue
                previous = statements_by_chunk[chunk_index][statement_index - 1]
                if (
                    len(previous.split()) >= 6
                    and not self._is_low_information(previous)
                    and not previous.rstrip().endswith(("?", ":"))
                ):
                    add(chunk_index, statement_index - 1)

        ordered_indexes = sorted(
            range(len(selected)),
            key=lambda index: selected_keys[index],
        )
        return [selected[index] for index in ordered_indexes]

    @staticmethod
    @staticmethod
    def _normalize_statement(statement: str) -> str:
        return re.sub(r"\s+", " ", statement).strip().casefold()

    @classmethod
    def _is_procedural_lead_in(cls, statement: str) -> bool:
        normalized = cls._normalize_statement(statement)
        lead_in_patterns = (
            r"^the .+ (works|is) as follows\.?$",
            r"^as follows\.?$",
            r"^for example:?$",
            r"^look at the following example[:.]?$",
        )
        return any(
            re.fullmatch(pattern, normalized)
            for pattern in lead_in_patterns
        )

    @classmethod
    def _is_low_information(cls, statement: str) -> bool:
        normalized = cls._normalize_statement(statement)
        if len(normalized) < 10:
            return True
        return cls._is_procedural_lead_in(statement)

    @staticmethod
    def _quantity_digit_bonus(query: str, statement: str) -> int:
        if re.match(r"\s*how\s+(?:many|much)\b", query, re.IGNORECASE):
            return 1 if re.search(r"\d", statement) else 0
        return 0

    def _satisfies_quantity(
        self, statement: str, clause_terms: frozenset[str]
    ) -> bool:
        asked = clause_terms & _QUANTITY_QUERY_TERMS
        if not asked:
            return True
        terms = self._terms(statement)
        if asked & terms or terms & _NUMBER_WORDS:
            return True
        if re.search(r"\d", statement):
            return True
        topic = clause_terms - _QUANTITY_QUERY_TERMS
        tokens = [
            self._normalize_term(t) for t in re.findall(r"\w+", statement)
        ]
        for index, token in enumerate(tokens):
            if token != "one":
                continue
            neighbors = set(tokens[max(index - 1, 0) : index])
            neighbors.update(tokens[index + 1 : index + 2])
            if topic & neighbors:
                return True
        return False

    _AREA_UNIT_RE = re.compile(
        r"km\s*\^?\s*2|km\u00b2|\bsq\.?\s*(?:mi|km|miles?)\b|"
        r"\bsquare\s+(?:kilomet|mile|met)|\bhectares?\b|\bacres?\b",
        re.IGNORECASE,
    )
    _DENSITY_RE = re.compile(
        r"/\s*(?:km|sq|mi)|\bper\s+(?:square|sq|km)", re.IGNORECASE
    )
    _POPULATION_RE = re.compile(
        r"\b(?:population|inhabitants?|residents?)\b", re.IGNORECASE
    )
    _CITE_RE = re.compile(r"\^\[[^\]]*\]\^")
    _MEASURE_PREFIXES = (
        ("population", ("popul", "inhabit", "resident")),
        ("area", ("area", "squar", "big")),
        ("density", ("densit",)),
    )

    def _wanted_measures(self, clause_terms: frozenset[str]) -> set[str]:
        return {
            measure
            for measure, prefixes in self._MEASURE_PREFIXES
            if any(t.startswith(p) for t in clause_terms for p in prefixes)
        }

    def _row_group(self, text: str, statement: str) -> str:
        position = text.find(statement)
        if position < 0:
            return ""
        for line in reversed(text[:position].splitlines()):
            cleaned = self._CITE_RE.sub("", line).strip().strip("|").strip()
            if not cleaned or not re.search(r"[A-Za-z]", cleaned):
                continue
            if re.match(r"[\u2022*\-]", cleaned):
                continue
            cells = [cell.strip() for cell in cleaned.split("|")]
            if len(cells) == 1 and self._is_heading_line(cleaned):
                return cleaned
            if len(cells) > 1 and (not any(cells[1:]) or cells[1] == cells[0]):
                return cells[0]
            return ""
        return ""

    def _statement_measure(self, text: str, statement: str) -> str | None:
        measures: set[str] = set()
        if self._DENSITY_RE.search(statement):
            measures.add("density")
        elif self._AREA_UNIT_RE.search(statement):
            measures.add("area")
        if self._POPULATION_RE.search(statement):
            measures.add("population")
        if len(measures) == 1:
            return next(iter(measures))
        if measures:
            return None
        group = self._row_group(text, statement).lower()
        for measure, key in (
            ("density", "densit"),
            ("population", "popul"),
            ("area", "area"),
        ):
            if key in group:
                return measure
        return None

    def _measure_compatible(
        self, text: str, statement: str, clause_terms: frozenset[str]
    ) -> bool:
        wanted = self._wanted_measures(clause_terms)
        if not wanted:
            return True
        found = self._statement_measure(text, statement)
        if found is None:
            return "|" not in statement
        return found in wanted

    def _group_terms(self, text: str, statement: str) -> frozenset[str]:
        if "|" not in statement:
            return frozenset()
        return self._terms(self._row_group(text, statement))

    def _candidate_path(
        self, candidate: tuple[int, int, int, RetrievedChunk, str]
    ) -> tuple[str, ...]:
        group = self._row_group(candidate[3].text, candidate[4]) if "|" in candidate[4] else ""
        path = tuple(candidate[3].heading_path)
        return path + (group,) if group else path

    def _asks_name_origin(
        self, clause_terms: frozenset[str], why_called: bool
    ) -> bool:
        return bool(
            "etymology" in clause_terms
            or ("name" in clause_terms and clause_terms & _NAME_ORIGIN_TRIGGERS)
            or ("nam" in clause_terms and "after" in clause_terms)
            or (why_called and clause_terms & {"call", "nam"})
        )

    def _satisfies_naming(
        self,
        statement: str,
        heading_path: tuple[str, ...],
        clause_terms: frozenset[str],
        why_called: bool,
    ) -> bool:
        if not self._asks_name_origin(clause_terms, why_called):
            return True
        cues = self._terms(" ".join(_NAME_CUE_WORDS))
        seen = self._terms(statement) | self._terms(" ".join(heading_path))
        return bool(cues & seen)

    @staticmethod
    def _min_matches_required(query_terms: frozenset[str]) -> int:
        count = len(query_terms)
        if count >= 9:
            return 4
        if count >= 7:
            return 3
        if count >= 3:
            return 2
        return 1

    @staticmethod
    def _distinctive_terms(query_terms: frozenset[str]) -> frozenset[str]:
        return frozenset(
            term
            for term in query_terms
            if len(term) >= 3 or any(ch.isdigit() or ch == "_" for ch in term)
        )

    def _exclusion_terms(
        self, query: str
    ) -> tuple[frozenset[str], frozenset[str]]:
        match = _EXCLUSION_RE.search(query)
        if match is None:
            return frozenset(), frozenset()
        noun = _ASKED_NOUN_RE.match(query)
        return (
            self._terms(match.group(1)),
            self._terms(noun.group(1)) if noun else frozenset(),
        )

    def _respects_exclusion(
        self, statement: str, excluded: frozenset[str], noun: frozenset[str]
    ) -> bool:
        if not excluded:
            return True
        terms = self._terms(statement)
        if excluded <= terms:
            return False
        return not noun or noun <= terms

    def _content_terms(self, query_terms: frozenset[str]) -> frozenset[str]:
        generic = frozenset(
            self._normalize_term(w)
            for w in (
                *_GENERIC_QUERY_WORDS,
                *_AUXILIARY_QUERY_WORDS,
                *_QUESTION_SCAFFOLD_WORDS,
            )
        )
        return frozenset(query_terms - generic)

    _SYNONYM_WORDS = (
        "create created creator creating founded founder invent invented inventor "
        "design designed designer develop developed developer conceive conceived "
        "author authored"
    )
    _AGENT_QUERY_RE = re.compile(
        r"^\s*who\s+(?:\w+\s+)?(?:created|founded|invented|designed|developed|"
        r"authored|conceived|wrote|built|discovered)\b",
        re.IGNORECASE,
    )

    _CONTRIBUTION_WORDS = (
        "contribution contributions contribute contributed propose proposes "
        "proposed introduce introduces introduced innovation innovations "
        "innovative idea ideas"
    )

    def _expand_evidence_terms(self, terms):
        groups = getattr(self, "_syn_groups_cache", None)
        if groups is None:
            groups = (
                self._terms(self._SYNONYM_WORDS, initialisms=False),
                self._terms(self._CONTRIBUTION_WORDS, initialisms=False),
            )
            self._syn_groups_cache = groups
        terms = frozenset(terms)
        for group in groups:
            if terms & group:
                terms = terms | group
        return terms

    def _satisfies_agent(self, query: str, statement: str) -> bool:
        if not self._AGENT_QUERY_RE.match(query):
            return True
        qwords = {w.lower() for w in re.findall(r"[A-Za-z][\w'-]*", query)}
        words = re.findall(r"[A-Za-z][\w'-]*", statement)
        return any(
            w[0].isupper() and w.lower() not in qwords
            for w in words[1:]
        )

    _SUBJECTIVE_RE = re.compile(r"\bfavou?rites?\b", re.IGNORECASE)

    def _asks_unstated_preference(self, query: str, chunks) -> bool:
        if not self._SUBJECTIVE_RE.search(query):
            return False
        return not any(
            self._SUBJECTIVE_RE.search(chunk.text)
            or self._SUBJECTIVE_RE.search(" ".join(chunk.heading_path))
            for chunk in chunks
        )

    def _content_match_count(
        self,
        candidate: tuple[int, int, int, RetrievedChunk, str],
        content_terms: frozenset[str],
    ) -> int:
        evidence_terms = (
            self._terms(candidate[4])
            | self._terms(" ".join(candidate[3].heading_path))
            | self._group_terms(candidate[3].text, candidate[4])
        )
        return len(content_terms & self._expand_evidence_terms(evidence_terms))

    def _has_distinctive_match(
        self,
        statement: str,
        heading_path: tuple[str, ...],
        distinctive_terms: frozenset[str],
    ) -> bool:
        if not distinctive_terms:
            return True
        evidence_terms = self._expand_evidence_terms(
            self._terms(statement) | self._terms(" ".join(heading_path))
        )
        return bool(distinctive_terms & evidence_terms)

    @staticmethod
    def _is_heading_line(line: str) -> bool:
        if "|" in line and re.search(r"[A-Za-z0-9]", line):
            return False
        body = re.sub(r"^\d+(?:\.\d+)*[.)]?\s+", "", line)
        numbered = body != line
        words = body.split()
        if not words or len(words) > 6 or body[-1] in ".!?:;":
            return False
        return numbered or all(w[0].isupper() for w in words if w[0].isalpha())

    _ROW_RE = re.compile(r"^[\u2022*\-\s]*([^|]{1,60}?)\s*\|\s*\S")

    def _row_label_bonus(
        self, statement: str, content_terms: frozenset[str]
    ) -> int:
        match = self._ROW_RE.match(statement)
        if not match:
            return 0
        return int(bool(self._terms(match.group(1)) & content_terms))

    _CODE_LINE_RE = re.compile(
        r"^(?:>>>|\.\.\.(?:\s|$)|Traceback\b|File \"|"
        r"(?:def|class|import)\s+\w|"
        r"raise\s+[A-Z]\w*(?:\(|\s*$|\s+#|\s+from\b)|"
        r"(?:try|finally):\s*$|except\b.*:\s*$)"
    )

    @classmethod
    def _is_code_line(cls, raw_line: str, stripped: str) -> bool:
        if raw_line.startswith(("\t", "    ")) and not re.match(
            r"^(?:[-*\u2022]|\d+[.)])\s", stripped
        ):
            return True
        return bool(cls._CODE_LINE_RE.match(stripped))

    def _entity_terms(self, query: str) -> frozenset[str]:
        tokens = re.findall(r"\w+", query)
        tail = tokens[1:]
        capitalized = [t for t in tail if t[0].isupper()]
        if tail and len(capitalized) * 2 > len(tail):
            return frozenset()
        return frozenset(
            self._normalize_term(t)
            for t in capitalized
            if not t.isupper() and not any(ch.isdigit() for ch in t)
        )

    _SELF_REFERENCE_RE = re.compile(
        r"^\W*(?:our|we|this\s+(?:paper|work|study|article)|"
        r"in\s+this\s+(?:paper|work|study|article))\b",
        re.IGNORECASE,
    )

    def _has_entity_terms(
        self,
        statement: str,
        heading_path: tuple[str, ...],
        entities: frozenset[str],
        chunk_text: str = "",
    ) -> bool:
        if not entities:
            return True
        evidence = self._terms(statement) | self._terms(" ".join(heading_path))
        if entities <= evidence:
            return True
        if chunk_text and self._SELF_REFERENCE_RE.match(statement):
            return entities <= (evidence | self._terms(chunk_text))
        return False

    @staticmethod
    def _is_fenced_prose(stripped: str) -> bool:
        words = stripped.split()
        if len(words) < 8 or stripped[-1] not in ".!?":
            return False
        wordlike = sum(
            1
            for word in words
            if re.fullmatch(r"[A-Za-z][A-Za-z'’-]*[,.;:!?]?", word)
        )
        return wordlike / len(words) >= 0.6

    def _candidate_statements(self, text: str) -> list[str]:
        blocks: list[str] = []
        buffer: list[str] = []

        def flush() -> None:
            if buffer:
                blocks.append("\n".join(buffer))
                buffer.clear()

        lines = text.splitlines()
        spans = fence_blocks(lines)
        marker_lines = {i for start, end in spans for i in (start, end)}
        fenced_lines = {i for start, end in spans for i in range(start + 1, end)}
        for index, raw_line in enumerate(lines):
            stripped = raw_line.strip()
            if index in marker_lines:
                flush()
                continue
            in_fence = index in fenced_lines
            if (
                (in_fence and not self._is_fenced_prose(stripped))
                or not stripped
                or stripped.startswith("#")
                or self._is_heading_line(stripped)
                or self._is_code_line(raw_line, stripped)
            ):
                flush()
                continue
            if buffer and (
                buffer[-1][-1] in ".!?:;"
                or re.match(r"^(?:[-*\u2022]|\d+[.)])\s", stripped)
            ):
                flush()
            buffer.append(raw_line.rstrip())
        flush()

        statements: list[str] = []
        for block in blocks:
            statements.extend(
                statement.strip()
                for statement in self._SENTENCE_SPLIT_RE.split(block)
                if statement.strip()
                and not self._is_caption_or_math(statement.strip())
            )
        return statements

    _SENTENCE_SPLIT_RE = re.compile(
        r"(?<=[.!?])(?<!\bP\.L\.)(?<!\bU\.S\.)(?<!\bNo\.)(?<!\bFig\.)"
        r"(?<!\bEq\.)(?<!\bSec\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bSt\.)"
        r"\s+(?![a-z])|;\s+"
    )
    _CAPTION_RE = re.compile(r"^(?:Figure|Fig\.|Table)\s*\d+[A-Za-z]?\s*[:.]", re.IGNORECASE)
    _LATEX_RE = re.compile(
        r"\\(?:mathrm|mathbf|frac|sqrt|text|displaystyle|cdot|sum|left|right|times)\b|[_^]\{"
    )

    @classmethod
    def _is_caption_or_math(cls, statement: str) -> bool:
        return bool(cls._CAPTION_RE.match(statement) or cls._LATEX_RE.search(statement))

    _REFERENCE_HEADINGS = frozenset({
        "references", "external links", "further reading", "notes",
        "bibliography", "citations", "sources", "see also",
    })

    @classmethod
    def _is_reference_section(cls, heading_path) -> bool:
        return any(str(h).strip().lower() in cls._REFERENCE_HEADINGS for h in heading_path)

    @staticmethod
    def _looks_like_title(statement: str) -> bool:
        s = statement.strip()
        if not s or s[-1] in ".!?:;" or "|" in s:
            return False
        words = s.split()
        return len(words) >= 4 and sum(w[:1].isupper() for w in words) / len(words) >= 0.7

    def _body_match_count(self, candidate, content_terms) -> int:
        return len(
            content_terms
            & (self._terms(candidate[4]) | self._group_terms(candidate[3].text, candidate[4]))
        )

    _LEADING_PRONOUN_RE = re.compile(
        r"^(?:it|this|that|these|those|they|he|she)\b", re.IGNORECASE
    )

    def _term_weights(
        self,
        terms: frozenset[str],
        candidates: list[tuple[int, int, int, RetrievedChunk, str]],
    ) -> dict[str, float]:
        total = len(candidates)
        weights: dict[str, float] = {}
        for term in terms:
            frequency = sum(
                1
                for candidate in candidates
                if term
                in self._terms(candidate[4])
                | self._terms(" ".join(candidate[3].heading_path))
            )
            weights[term] = math.log((total + 1) / (frequency + 1)) + 1.0
        return weights

    def _weighted_score(
        self,
        candidate: tuple[int, int, int, RetrievedChunk, str],
        terms: frozenset[str],
        weights: dict[str, float],
    ) -> float:
        body_terms = self._terms(candidate[4])
        heading_terms = self._terms(" ".join(candidate[3].heading_path))
        body_matches = terms & body_terms
        heading_only = (terms & heading_terms) - body_matches
        if body_matches:
            score = sum(weights.get(term, 1.0) for term in body_matches | heading_only)
        else:
            score = 0.25 * sum(weights.get(term, 1.0) for term in heading_only)
        if self._LEADING_PRONOUN_RE.match(candidate[4].strip()):
            score *= 0.6
        if terms & self._terms(
            " ".join(self._OVERVIEW_CUES), initialisms=False
        ) and any(
            self._OVERVIEW_HEADING_RE.match(str(h).strip())
            for h in candidate[3].heading_path
        ):
            score *= 1.5
        return score

    _OVERVIEW_CUES = (
        "contribution", "contributions", "innovation", "innovative", "idea",
        "claim", "claims", "purpose", "goal", "summary", "overview", "novel",
        "proposed", "introduced",
    )
    _OVERVIEW_HEADING_RE = re.compile(
        r"^(?:\d+(?:\.\d+)*\.?\s*)?(?:abstract|introduction|conclusions?|summary|"
        r"overview|executive summary|main messages|key messages)\b",
        re.IGNORECASE,
    )

    def _is_ambiguous_reference(self, query: str) -> bool:
        """True when a pronoun points at nothing the question names."""
        if not _DEICTIC_RE.search(query):
            return False
        informative = self._content_terms(self._query_terms(query))
        return len(informative) < 2

    def _query_terms(self, query: str) -> frozenset[str]:
        query = _ATTRIBUTION_RE.sub(" ", query)
        if _WHY_HOW_RE.match(query):
            query = _COMPARISON_TAIL_RE.sub(" ", query)
        return frozenset(
            term
            for term in self._terms(query, initialisms=False)
            if term and term not in _STOPWORDS
        )

    def _query_clauses(self, query: str) -> tuple[frozenset[str], ...]:
        separators = r"[,;:]|\b(?:and|or|versus|vs\.?)\b"
        if re.match(r"\s*(?:compare|comparing)\b", query, re.IGNORECASE):
            separators += r"|\bwith\b"
        elif re.match(r"\s*which\b", query, re.IGNORECASE):
            separators += r"|\b(?:lasts?|longer|shorter)\b"

        return tuple(
            terms
            for clause in re.split(separators, query, flags=re.IGNORECASE)
            if (terms := self._query_terms(clause))
        )

    def _has_direct_comparison(self, query: str, statement: str) -> bool:
        query_terms = self._query_terms(query)
        statement_terms = self._terms(statement)
        matched_terms = query_terms & statement_terms
        return len(matched_terms) >= self._min_matches_required(query_terms)

    def _terms(self, text: str, *, initialisms: bool = True) -> frozenset[str]:
        terms = {
            self._normalize_term(term)
            for term in re.findall(r"\w+", text)
            if term
        }
        if initialisms:
            terms |= self._initialism_terms(text)
        return frozenset(terms)

    def _initialism_terms(self, text: str) -> frozenset[str]:
        words = re.findall(r"[A-Za-z]+", text)
        found: set[str] = set()
        for size in (2, 3):
            for i in range(len(words) - size + 1):
                window = words[i : i + size]
                if any(len(w) < 3 or w.casefold() in _STOPWORDS for w in window):
                    continue
                found.add("".join(w[0] for w in window).casefold())
        return frozenset(found)

    def _normalize_term(self, term: str) -> str:
        normalized = term.casefold()

        if normalized.endswith("ies") and len(normalized) > 4:
            normalized = normalized[:-3] + "y"
        elif normalized.endswith(("ches", "shes", "sses", "xes", "zes")) and len(
            normalized
        ) > 4:
            normalized = normalized[:-2]
        elif normalized.endswith("s") and not normalized.endswith("ss"):
            normalized = normalized[:-1]

        for suffix in ("ation", "tion", "ing", "ed", "ate"):
            if normalized.endswith(suffix) and len(normalized) > len(
                suffix
            ) + 2:
                normalized = normalized[: -len(suffix)]
                break

        return self._TERM_ALIASES.get(normalized, normalized)

    _TERM_ALIASES: ClassVar[dict[str, str]] = {
        "people": "popul",
        "inhabitant": "popul",
        "rnn": "recurrent",
        "mandatory": "voluntary",
        "requir": "voluntary",
        "compulsory": "voluntary",
        "optional": "voluntary",
        "graduat": "reach",
        "attain": "reach",
    }

    _VERIFICATION_STATUS_BY_INTERNAL_STATUS: ClassVar[dict[str, VerificationStatus]] = {
        "verified_exact_source_span": "verified",
        "verified_chunk_evidence": "verified",
        "verified_bounded_excerpt": "verified",
        "source_unavailable": "source_unavailable",
        "quote_mismatch": "unverified",
        "invalid_offsets": "unverified",
    }

    _MAX_FOCUSED_QUOTE_CHARS = 600

    @staticmethod
    def _focus_quote(text: str, statements: tuple[str, ...]) -> str | None:
        spans = []
        for statement in statements:
            start = text.find(statement)
            if start >= 0:
                spans.append((start, start + len(statement)))
        if not spans:
            return None
        start = min(a for a, _ in spans)
        end = max(b for _, b in spans)
        if end - start > RagAnswerService._MAX_FOCUSED_QUOTE_CHARS:
            start, end = spans[0]
        return text[start:end].strip() or None

    async def _to_citation(
        self,
        chunk: RetrievedChunk,
        *,
        access_context: AccessContext,
        statements: tuple[str, ...] = (),
    ) -> RagCitation | None:
        source_text: str | None = None

        if (
            chunk.citation_origin == "exact_source_span"
            and self._revision_source_repository is not None
        ):
            source_text = await self._revision_source_repository.get_revision_source_text(
                access_context=access_context,
                revision_id=chunk.revision_id,
            )

        effective_origin = chunk.citation_origin
        quote = chunk.quote
        char_start = chunk.char_start
        char_end = chunk.char_end

        if chunk.citation_origin == "bounded_excerpt":
            char_start = 0
            char_end = min(len(chunk.text), 240)
            quote = chunk.text[:char_end]
        elif chunk.citation_origin in {"chunk_evidence", "exact_source_span"} and not quote:
            quote = chunk.text

        if chunk.citation_origin == "chunk_evidence" and statements:
            quote = self._focus_quote(chunk.text, statements) or quote

        if (
            chunk.citation_origin == "exact_source_span"
            and statements
            and isinstance(chunk.char_start, int)
            and chunk.quote == chunk.text
        ):
            focused = self._focus_quote(chunk.text, statements)
            offset = chunk.text.find(focused) if focused else -1
            if offset >= 0:
                quote = focused
                char_start = chunk.char_start + offset
                char_end = char_start + len(focused)

        verification = verify_citation(
            citation_origin=effective_origin,
            chunk_text=chunk.text,
            source_text=source_text,
            char_start=char_start,
            char_end=char_end,
            quote=quote,
        )

        if not verification.verified_quote:
            return None

        if verification.citation_origin == "bounded_excerpt" or verification.exact_source_span:
            final_char_start = char_start
            final_char_end = char_end
        else:
            final_char_start = None
            final_char_end = None
            if (
                verification.status
                in {"verified_chunk_evidence", "source_unavailable"}
                and isinstance(chunk.char_start, int)
                and isinstance(chunk.char_end, int)
                and chunk.char_end - chunk.char_start == len(chunk.text)
            ):
                offset = chunk.text.find(verification.verified_quote)
                if offset >= 0:
                    final_char_start = chunk.char_start + offset
                    final_char_end = final_char_start + len(
                        verification.verified_quote
                    )

        final_citation_origin = verification.citation_origin

        return RagCitation(
            chunk_id=chunk.chunk_id,
            revision_id=chunk.revision_id,
            document_id=chunk.document_id,
            source_url=chunk.source_url,
            final_url=chunk.final_url,
            heading_path=chunk.heading_path,
            char_start=final_char_start,
            char_end=final_char_end,
            chunk_char_start=chunk.char_start,
            chunk_char_end=chunk.char_end,
            quote=verification.verified_quote,
            citation_origin=final_citation_origin,
            verification_status=self._VERIFICATION_STATUS_BY_INTERNAL_STATUS[
                verification.status
            ],
        )

    def _record(
        self,
        *,
        query: str,
        answer: RagAnswer,
        access_context: AccessContext,
        selected_evidence_count: int,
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
        elif answer.abstention_reason:
            abstention_reason = answer.abstention_reason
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
                access_label_count=len(access_context.permitted_access_labels),
                has_access_context=True,
                has_owner_identity=bool(access_context.user_id),
                query_term_count=len(query_terms),
                min_matches_required=self._min_matches_required(query_terms),
                max_statement_matches=max_statement_matches,
                abstention_reason=abstention_reason,
            )
        )
