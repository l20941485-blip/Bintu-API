"""Embedding providers for hybrid RAG retrieval."""

from __future__ import annotations

import asyncio
import hashlib
import math
import os
import re
from collections.abc import Sequence
from typing import Any, Protocol

from bintu.rag.hybrid import EMBEDDING_DIMENSIONS

EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"


class Embedder(Protocol):
    model_name: str

    async def embed_passages(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class FastEmbedEmbedder:
    """Local ONNX embeddings through fastembed; the model loads on first use."""

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME) -> None:
        self.model_name = model_name
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            from fastembed import TextEmbedding

            cache_dir = os.getenv("BINTU_EMBEDDING_CACHE_DIR", "").strip() or None
            self._model = TextEmbedding(self.model_name, cache_dir=cache_dir)
        return self._model

    def _passages(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._load().embed(texts)]

    def _query(self, text: str) -> list[float]:
        return next(iter(self._load().query_embed([text]))).tolist()

    async def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        return await asyncio.to_thread(self._passages, list(texts))

    async def embed_query(self, text: str) -> list[float]:
        return await asyncio.to_thread(self._query, text)


class FakeEmbedder:
    """Deterministic hashed bag-of-words vectors for tests."""

    model_name = "fake-hashed-bow"

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            digest = hashlib.sha256(word.encode("utf-8")).digest()
            vector[int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSIONS] += 1.0
        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector] if norm else vector

    async def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._vector(text)
