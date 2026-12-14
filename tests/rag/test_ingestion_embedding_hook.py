from types import SimpleNamespace

import pytest

from bintu.rag import ingestion_workflow
from bintu.rag.embedding import FakeEmbedder


class _Response:
    data = 1


class _Call:
    def __init__(self, client, name, params):
        client.calls.append((name, params))

    async def execute(self):
        return _Response()


class _Client:
    def __init__(self):
        self.calls = []

    def rpc(self, name, params):
        return _Call(self, name, params)


class _Broken:
    model_name = "broken"

    async def embed_passages(self, texts):
        raise RuntimeError("down")

    async def embed_query(self, text):
        raise RuntimeError("down")


def _ingested():
    chunk = SimpleNamespace(
        document_id="d1",
        chunk_id="c1",
        text="hello world",
        heading_path=("Intro",),
        chunk_sha256="abc",
    )
    return SimpleNamespace(chunks=(chunk,))


@pytest.mark.asyncio
async def test_no_embedder_means_no_embedding_calls(monkeypatch):
    monkeypatch.setattr(ingestion_workflow, "_default_embedder", lambda: None)
    client = _Client()
    await ingestion_workflow._embed_ingested_chunks(client, _ingested())
    assert client.calls == []


@pytest.mark.asyncio
async def test_embedder_stores_vectors_with_chunk_hash(monkeypatch):
    monkeypatch.setattr(ingestion_workflow, "_default_embedder", lambda: FakeEmbedder())
    client = _Client()
    await ingestion_workflow._embed_ingested_chunks(client, _ingested())
    name, params = client.calls[0]
    assert name == "store_rag_chunk_embeddings"
    assert params["p_rows"][0]["chunk_sha256"] == "abc"


@pytest.mark.asyncio
async def test_embedding_failure_does_not_raise(monkeypatch):
    monkeypatch.setattr(ingestion_workflow, "_default_embedder", lambda: _Broken())
    client = _Client()
    await ingestion_workflow._embed_ingested_chunks(client, _ingested())
    assert client.calls == []
