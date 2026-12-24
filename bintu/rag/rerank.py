"""Local cross-encoder reranking for answer-sentence selection."""
from __future__ import annotations

import os
import re
import tempfile
import threading

_MODEL = os.environ.get("RAG_RERANK_MODEL", "ms-marco-MiniLM-L-12-v2")
_CACHE = os.environ.get("RAG_RERANK_CACHE") or os.path.join(
    tempfile.gettempdir(), "flashrank"
)
_lock = threading.Lock()
_ranker = None


def rerank_enabled() -> bool:
    return os.environ.get("RAG_ANSWER_MODE", "legacy").lower() == "rerank"


def low_threshold() -> float:
    return float(os.environ.get("RAG_RERANK_LOW", "0.05"))


def high_threshold() -> float:
    return float(os.environ.get("RAG_RERANK_HIGH", "0.35"))


def confidence_label(score: float) -> str:
    if score >= high_threshold():
        return "high"
    if score >= low_threshold():
        return "low"
    return "none"


def _get_ranker():
    global _ranker
    if _ranker is None:
        with _lock:
            if _ranker is None:
                from flashrank import Ranker
                os.makedirs(_CACHE, exist_ok=True)
                _ranker = Ranker(model_name=_MODEL, cache_dir=_CACHE)
    return _ranker


def score_passages(query: str, passages: list[str]) -> list[float]:
    if not passages:
        return []
    from flashrank import RerankRequest
    request = RerankRequest(
        query=query,
        passages=[{"id": i, "text": p} for i, p in enumerate(passages)],
    )
    scores = [0.0] * len(passages)
    for item in _get_ranker().rerank(request):
        scores[int(item["id"])] = float(item["score"])
    return scores


_NUMERIC_Q = re.compile(
    r"^\s*(?:how\s+(?:many|much|long|large|big|old|far|often)\b"
    r"|what\s+(?:is|was|are|were)\s+the\s+(?:number|total|size|amount|count)\b)",
    re.IGNORECASE,
)
_WHEN_Q = re.compile(r"^\s*when\b", re.IGNORECASE)
_DIGIT = re.compile(r"\d")
_YEAR = re.compile(r"\b(?:1\d|20)\d{2}\b")


def answer_type_bonus(query: str, statement: str) -> float:
    if _NUMERIC_Q.match(query):
        return 0.15 if _DIGIT.search(statement) else 0.0
    if _WHEN_Q.match(query):
        return 0.15 if _YEAR.search(statement) else 0.0
    return 0.0
