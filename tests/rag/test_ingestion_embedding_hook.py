import asyncio
import logging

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


class _Slow:
    model_name = "slow"

    async def embed_passages(self, texts):
        await asyncio.sleep(1)
        return []

    async def embed_query(self, text):
        return []


@pytest.mark.asyncio
async def test_no_embedder_logs_skip(monkeypatch, caplog):
    monkeypatch.setattr(ingestion_workflow, "_default_embedder", lambda: None)
    caplog.set_level(logging.INFO, logger=ingestion_workflow.logger.name)
    await ingestion_workflow._embed_ingested_chunks(_Client(), _ingested())
    messages = [r.getMessage() for r in caplog.records]
    assert any("embedding_after_ingest_skipped reason=no_embedder chunks=1" in m for m in messages)


@pytest.mark.asyncio
async def test_embedding_timeout_logs_and_does_not_raise(monkeypatch, caplog):
    monkeypatch.setattr(ingestion_workflow, "_default_embedder", lambda: _Slow())
    monkeypatch.setattr(ingestion_workflow, "EMBED_TIMEOUT_SECONDS", 0.01)
    caplog.set_level(logging.WARNING, logger=ingestion_workflow.logger.name)
    client = _Client()
    await ingestion_workflow._embed_ingested_chunks(client, _ingested())
    messages = [r.getMessage() for r in caplog.records]
    assert any("embedding_after_ingest_timeout chunks=1" in m for m in messages)
    assert client.calls == []
