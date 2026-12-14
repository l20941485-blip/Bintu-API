"""Persist chunk-window embeddings through a Supabase RPC."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from bintu.integrations.supabase import execute_supabase_rpc
from bintu.rag.embedding import Embedder
from bintu.rag.hybrid import DEFAULT_WINDOW_CHARS, split_into_windows

_BATCH_ROWS = 100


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
        owners: list[tuple[str, str, int]] = []
        texts: list[str] = []
        for chunk in chunks:
            heading = " > ".join(chunk.heading_path)
            for index, window in enumerate(
                split_into_windows(chunk.text, self._max_window_chars)
            ):
                owners.append((str(chunk.document_id), chunk.chunk_id, index))
                texts.append(f"{heading}\n{window}")
        if not texts:
            return 0

        vectors = await self._embedder.embed_passages(texts)
        rows = [
            {
                "document_id": document_id,
                "chunk_id": chunk_id,
                "window_index": window_index,
                "embedding": vector,
                "embedding_model": self._embedder.model_name,
            }
            for (document_id, chunk_id, window_index), vector in zip(owners, vectors)
        ]
        stored = 0
        for start in range(0, len(rows), _BATCH_ROWS):
            response = await execute_supabase_rpc(
                self._supabase_client,
                "store_rag_chunk_embeddings",
                {"p_rows": rows[start : start + _BATCH_ROWS]},
            )
            stored += int(response.data or 0)
        return stored
