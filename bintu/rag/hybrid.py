"""Pure helpers for hybrid (keyword + embedding) RAG retrieval."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence

EMBEDDING_DIMENSIONS = 384
DEFAULT_KEYWORD_WEIGHT = 0.2
DEFAULT_WINDOW_CHARS = 1200

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


def split_into_windows(text: str, max_chars: int = DEFAULT_WINDOW_CHARS) -> list[str]:
    """Split text into sentence-aligned windows of at most ``max_chars``."""
    if max_chars < 1:
        raise ValueError("max_chars must be >= 1")
    stripped = text.strip()
    if not stripped:
        return []

    windows: list[str] = []
    current = ""
    for sentence in _SENTENCE_BOUNDARY.split(stripped):
        sentence = sentence.strip()
        while len(sentence) > max_chars:
            if current:
                windows.append(current)
                current = ""
            windows.append(sentence[:max_chars])
            sentence = sentence[max_chars:].strip()
        if not sentence:
            continue
        candidate = f"{current} {sentence}" if current else sentence
        if len(candidate) > max_chars:
            windows.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        windows.append(current)
    return windows


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise ValueError("embedding dimensions differ")
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    if norm == 0.0:
        return 0.0
    return dot / norm


def best_window_similarity(
    query_embedding: Sequence[float],
    window_embeddings: Sequence[Sequence[float]],
) -> float | None:
    """Return the highest cosine similarity across a chunk's windows."""
    if not window_embeddings:
        return None
    return max(cosine_similarity(query_embedding, window) for window in window_embeddings)


def blend_score(
    semantic: float,
    keyword: float,
    keyword_weight: float = DEFAULT_KEYWORD_WEIGHT,
) -> float:
    if keyword_weight < 0:
        raise ValueError("keyword_weight must be >= 0")
    return semantic + keyword_weight * keyword


def blend_rankings(
    semantic: Mapping[str, float],
    keyword: Mapping[str, float],
    keyword_weight: float = DEFAULT_KEYWORD_WEIGHT,
) -> list[tuple[str, float]]:
    """Rank chunk ids by blended score; a missing signal counts as 0.0."""
    ranked = [
        (
            chunk_id,
            blend_score(
                semantic.get(chunk_id, 0.0),
                keyword.get(chunk_id, 0.0),
                keyword_weight,
            ),
        )
        for chunk_id in set(semantic) | set(keyword)
    ]
    ranked.sort(key=lambda item: (-item[1], -keyword.get(item[0], 0.0), item[0]))
    return ranked
