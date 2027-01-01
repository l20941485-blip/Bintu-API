"""Local cross-encoder reranking for answer-sentence selection."""
from __future__ import annotations

import logging
import os
import re
import tempfile
import threading
import time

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


_DEFAULT_MODEL = "ms-marco-MiniLM-L-12-v2"
_RETRY_SECONDS = 300.0
_log = logging.getLogger(__name__)
_failed_until = 0.0


def _log_rss(label):
    try:
        with open("/proc/self/status", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    _log.info("rerank rss %s: %s", label, line.split(":", 1)[1].strip())
                    return
    except OSError:
        return


def _build_ranker():
    from flashrank import Ranker

    names = [_MODEL]
    if _MODEL != _DEFAULT_MODEL:
        names.append(_DEFAULT_MODEL)
    last = None
    for name in names:
        try:
            os.makedirs(_CACHE, exist_ok=True)
            ranker = Ranker(model_name=name, cache_dir=_CACHE)
            if name != _MODEL:
                _log.warning("rerank model %s unavailable, using %s", _MODEL, name)
            return ranker
        except Exception as exc:
            last = exc
            _log.warning("rerank model %s failed to load: %r", name, exc)
    raise RuntimeError("no rerank model could be loaded") from last


def _get_ranker():
    global _ranker, _failed_until
    if _ranker is not None:
        return _ranker
    with _lock:
        if _ranker is not None:
            return _ranker
        if time.monotonic() < _failed_until:
            raise RuntimeError("reranker unavailable (cooling down)")
        try:
            _ranker = _build_ranker()
            _log_rss("model loaded")
        except Exception:
            _failed_until = time.monotonic() + _RETRY_SECONDS
            raise
    return _ranker


def warm_up() -> bool:
    """Load the model at startup so a broken setup shows in deploy logs."""
    if not rerank_enabled():
        return False
    try:
        _get_ranker()
        return True
    except Exception:
        _log.exception("rerank warm-up failed")
        return False


_SCORE_CACHE: dict[tuple[str, str, str], float] = {}
_SCORE_CACHE_MAX = 512
_cache_lock = threading.Lock()
_gate = threading.BoundedSemaphore(int(os.environ.get("RAG_RERANK_CONCURRENCY", "1")))


class RerankBusy(RuntimeError):
    pass


def pool_max() -> int:
    return max(1, int(os.environ.get("RAG_RERANK_POOL", "12")))


def score_passages(query: str, passages: list[str]) -> list[float]:
    if not passages:
        return []
    scores: list[float | None] = [None] * len(passages)
    with _cache_lock:
        for i, p in enumerate(passages):
            cached = _SCORE_CACHE.get((_MODEL, query, p))
            if cached is not None:
                scores[i] = cached
    missing = [i for i, s in enumerate(scores) if s is None]
    if not missing:
        return [float(s) for s in scores]
    if not _gate.acquire(blocking=False):
        raise RerankBusy("reranker busy")
    try:
        from flashrank import RerankRequest
        request = RerankRequest(
            query=query,
            passages=[{"id": n, "text": passages[i]} for n, i in enumerate(missing)],
        )
        for item in _get_ranker().rerank(request):
            scores[missing[int(item["id"])]] = float(item["score"])
        _log_rss(f"scored {len(missing)} of {len(passages)} passages")
    finally:
        _gate.release()
    result = [0.0 if s is None else float(s) for s in scores]
    with _cache_lock:
        for i in missing:
            _SCORE_CACHE[(_MODEL, query, passages[i])] = result[i]
        while len(_SCORE_CACHE) > _SCORE_CACHE_MAX:
            del _SCORE_CACHE[next(iter(_SCORE_CACHE))]
    return result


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
