import logging
from types import SimpleNamespace

import pytest

from bintu.rag.embedding import FakeEmbedder
from bintu.rag.embedding_store import SupabaseEmbeddingStore


class _Call:
    def __init__(self, client, name, params):
        client.calls.append((name, params))
        self._rows = len(params["p_rows"])

    async def execute(self):
        return SimpleNamespace(data=self._rows)


class _Client:
    def __init__(self):
        self.calls = []

    def rpc(self, name, params):
        return _Call(self, name, params)


class _Flaky:
    model_name = "flaky"

    def __init__(self):
        self._inner = FakeEmbedder()

    async def embed_passages(self, texts):
        if any("bad" in text for text in texts):
            raise RuntimeError("boom")
        return await self._inner.embed_passages(texts)


def _chunk(chunk_id, text):
    return SimpleNamespace(
        document_id="d1", chunk_id=chunk_id, text=text,
        heading_path=("Intro",), chunk_sha256=f"sha-{chunk_id}",
    )


@pytest.mark.asyncio
async def test_failed_window_keeps_other_vectors_and_logs_details(caplog):
    caplog.set_level(logging.WARNING)
    client = _Client()
    store = SupabaseEmbeddingStore(client, _Flaky())
    stored = await store.store_chunks([_chunk("c1", "good text"), _chunk("c2", "bad text")])
    assert stored == 1
    rows = client.calls[0][1]["p_rows"]
    assert [r["chunk_id"] for r in rows] == ["c1"]
    messages = [r.getMessage() for r in caplog.records]
    assert any(
        "embedding_window_failed document_id=d1 chunk_id=c2 window=0 error=RuntimeError" in m
        for m in messages
    )
    assert any("embeddings_incomplete documents=d1 windows=2 failed=1" in m for m in messages)
