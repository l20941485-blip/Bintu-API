import asyncio
from types import SimpleNamespace

import pytest

from bintu.rag import embedding_store
from bintu.rag.embedding import FakeEmbedder
from bintu.rag.hybrid import EMBEDDING_DIMENSIONS, cosine_similarity


def test_fake_embedder_is_deterministic_and_semantic_overlap_scores_higher():
    embedder = FakeEmbedder()
    a, b, c = asyncio.run(
        embedder.embed_passages(
            ["rate limit per minute", "rate limit per minute", "backup retention days"]
        )
    )
    assert len(a) == EMBEDDING_DIMENSIONS
    assert a == b
    assert cosine_similarity(a, b) > cosine_similarity(a, c)


def test_store_chunks_sends_one_row_per_window(monkeypatch):
    calls = []

    async def fake_rpc(client, name, params, *args, **kwargs):
        calls.append((name, params))
        return SimpleNamespace(data=len(params["p_rows"]))

    monkeypatch.setattr(embedding_store, "execute_supabase_rpc", fake_rpc)
    chunks = [
        SimpleNamespace(document_id="d1", chunk_id="c1", text="First sentence. Second sentence.", heading_path=("Doc", "A")),
        SimpleNamespace(document_id="d1", chunk_id="c2", text="", heading_path=()),
        SimpleNamespace(document_id="d1", chunk_id="c3", text="x" * 250, heading_path=("Doc",)),
    ]
    store = embedding_store.SupabaseEmbeddingStore(object(), FakeEmbedder(), max_window_chars=100)

    stored = asyncio.run(store.store_chunks(chunks))

    assert stored == 4
    assert [name for name, _ in calls] == ["store_rag_chunk_embeddings"]
    rows = calls[0][1]["p_rows"]
    assert [(r["chunk_id"], r["window_index"]) for r in rows] == [
        ("c1", 0), ("c3", 0), ("c3", 1), ("c3", 2),
    ]
    assert all(r["document_id"] == "d1" for r in rows)
    assert all(r["embedding_model"] == "fake-hashed-bow" for r in rows)
    assert all(len(r["embedding"]) == EMBEDDING_DIMENSIONS for r in rows)


def test_store_chunks_with_nothing_to_embed_makes_no_call(monkeypatch):
    async def boom(*args, **kwargs):
        raise AssertionError("RPC must not be called")

    monkeypatch.setattr(embedding_store, "execute_supabase_rpc", boom)
    store = embedding_store.SupabaseEmbeddingStore(object(), FakeEmbedder())
    assert asyncio.run(store.store_chunks([])) == 0


class _ShortEmbedder:
    model_name = "short"

    async def embed_passages(self, texts):
        return []

    async def embed_query(self, text):
        return []


def _one_chunk():
    return [
        SimpleNamespace(
            document_id="d1", chunk_id="c1", text="hello world", heading_path=("Doc",)
        )
    ]


def test_store_chunks_skips_and_logs_short_vector_list(monkeypatch, caplog):
    import logging

    async def fake_rpc(client, name, params, *args, **kwargs):
        raise AssertionError("must not store when vectors are missing")

    monkeypatch.setattr(embedding_store, "execute_supabase_rpc", fake_rpc)
    caplog.set_level(logging.WARNING, logger=embedding_store.logger.name)
    store = embedding_store.SupabaseEmbeddingStore(object(), _ShortEmbedder())
    assert asyncio.run(store.store_chunks(_one_chunk())) == 0
    messages = [r.getMessage() for r in caplog.records]
    assert any("embedding_window_failed document_id=d1 chunk_id=c1 window=0" in m for m in messages)
    assert any("embeddings_incomplete documents=d1 windows=1 failed=1" in m for m in messages)


def test_store_chunks_logs_stored_count(monkeypatch, caplog):
    import logging

    async def fake_rpc(client, name, params, *args, **kwargs):
        return SimpleNamespace(data=len(params["p_rows"]))

    monkeypatch.setattr(embedding_store, "execute_supabase_rpc", fake_rpc)
    caplog.set_level(logging.INFO, logger=embedding_store.logger.name)
    store = embedding_store.SupabaseEmbeddingStore(object(), FakeEmbedder())
    asyncio.run(store.store_chunks(_one_chunk()))
    messages = [r.getMessage() for r in caplog.records]
    assert any("embeddings_stored chunks=1 windows=1 stored=1" in m for m in messages)
