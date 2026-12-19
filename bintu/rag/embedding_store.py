"""Persist chunk-window embeddings through a Supabase RPC."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Sequence
from typing import Any

from bintu.integrations.supabase import execute_supabase_rpc
from bintu.rag.embedding import Embedder
from bintu.rag.hybrid import DEFAULT_WINDOW_CHARS, split_into_windows

logger = logging.getLogger(__name__)

_BATCH_ROWS = 100
_EMBED_CONCURRENCY = 3


class SupabaseEmbeddingStore:
    def __init__(
        self,
        supabase_client: Any,
        embedder: Embedder,
        *,
        max_window_chars: int = DEFAULT_WINDOW_CHARS,
    ) -> None:
        self._supabase_client = supabase_client
        self._embedder = embedder
        self._max_window_chars = max_window_chars

    async def store_chunks(self, chunks: Sequence[Any]) -> int:
        """Embed every window of each persisted chunk and store the vectors."""
        owners: list[tuple[str, str, int, str]] = []
        texts: list[str] = []
        for chunk in chunks:
            heading = " > ".join(chunk.heading_path)
            chunk_sha256 = getattr(chunk, "chunk_sha256", None) or hashlib.sha256(
                chunk.text.encode("utf-8")
            ).hexdigest()
            for index, window in enumerate(
                split_into_windows(chunk.text, self._max_window_chars)
            ):
                owners.append(
                    (str(chunk.document_id), chunk.chunk_id, index, chunk_sha256)
                )
                texts.append(f"{heading}\n{window}")
        if not texts:
            return 0

        gate = asyncio.Semaphore(_EMBED_CONCURRENCY)

        async def embed_one(text: str) -> list[float] | Exception:
            async with gate:
                try:
                    vectors = await self._embedder.embed_passages([text])
                except Exception as exc:
                    return exc
            if len(vectors) != 1:
                return ValueError(f"embedder returned {len(vectors)} vectors for 1 window")
            return vectors[0]

        results = await asyncio.gather(*(embed_one(text) for text in texts))
        rows = []
        failed_documents: set[str] = set()
        failed = 0
        for (document_id, chunk_id, window_index, chunk_sha256), result in zip(
            owners, results, strict=True
        ):
            if isinstance(result, Exception):
                failed += 1
                failed_documents.add(document_id)
                logger.warning(
                    "embedding_window_failed document_id=%s chunk_id=%s window=%d error=%s detail=%s",
                    document_id, chunk_id, window_index, type(result).__name__, result,
                )
                continue
            rows.append(
                {
                    "document_id": document_id,
                    "chunk_id": chunk_id,
                    "window_index": window_index,
                    "embedding": result,
                    "embedding_model": self._embedder.model_name,
                    "chunk_sha256": chunk_sha256,
                }
            )
        if failed:
            logger.warning(
                "embeddings_incomplete documents=%s windows=%d failed=%d",
                ",".join(sorted(failed_documents)), len(texts), failed,
            )
        stored = 0
        for start in range(0, len(rows), _BATCH_ROWS):
            response = await execute_supabase_rpc(
                self._supabase_client,
                "store_rag_chunk_embeddings",
                {"p_rows": rows[start : start + _BATCH_ROWS]},
            )
            stored += int(response.data or 0)
        logger.info(
            "embeddings_stored chunks=%d windows=%d stored=%d",
            len(chunks), len(rows), stored,
        )
        if stored != len(rows):
            logger.warning(
                "embeddings_store_mismatch windows=%d stored=%d", len(rows), stored
            )
        return stored
