import asyncio
import json

import httpx
import pytest

from bintu.rag import embedding_edge
from bintu.rag.embedding_edge import EdgeFunctionEmbedder, EmbeddingError
from bintu.rag.hybrid import EMBEDDING_DIMENSIONS


def _embedder(handler):
    return EdgeFunctionEmbedder(
        "https://example.supabase.co/", "service-key", transport=httpx.MockTransport(handler)
    )


def test_one_window_per_request_and_headers():
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append((str(request.url), request.headers["authorization"], len(body["texts"])))
        return httpx.Response(200, json={"embeddings": [[0.1] * EMBEDDING_DIMENSIONS for _ in body["texts"]]})

    vectors = asyncio.run(_embedder(handler).embed_passages([f"text {i}" for i in range(20)]))

    assert len(vectors) == 20
    assert [size for _, _, size in calls] == [1] * 20
    assert calls[0][0] == "https://example.supabase.co/functions/v1/embed"
    assert calls[0][1] == "Bearer service-key"


def test_query_returns_single_vector():
    def handler(request):
        return httpx.Response(200, json={"embeddings": [[0.2] * EMBEDDING_DIMENSIONS]})

    vector = asyncio.run(_embedder(handler).embed_query("hello"))
    assert len(vector) == EMBEDDING_DIMENSIONS


def test_http_error_becomes_embedding_error_without_leaking_key():
    def handler(request):
        return httpx.Response(500, json={"error": "boom"})

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(_embedder(handler).embed_query("hello"))
    assert "500" in str(info.value)
    assert "service-key" not in str(info.value)


def test_wrong_dimensions_rejected():
    def handler(request):
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2]]})

    with pytest.raises(EmbeddingError):
        asyncio.run(_embedder(handler).embed_query("hello"))


def test_empty_input_makes_no_request():
    def handler(request):
        raise AssertionError("no request expected")

    assert asyncio.run(_embedder(handler).embed_passages([])) == []


def test_retries_once_on_gateway_error(monkeypatch):
    monkeypatch.setattr(embedding_edge, "_RETRY_DELAY_SECONDS", 0)
    statuses = iter([503, 200])

    def handler(request):
        if next(statuses) != 200:
            return httpx.Response(503)
        return httpx.Response(200, json={"embeddings": [[0.1] * EMBEDDING_DIMENSIONS]})

    assert len(asyncio.run(_embedder(handler).embed_passages(["hi"]))[0]) == EMBEDDING_DIMENSIONS


def test_resource_limit_is_not_retried(monkeypatch):
    monkeypatch.setattr(embedding_edge, "_RETRY_DELAY_SECONDS", 0)
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(546)

    with pytest.raises(EmbeddingError):
        asyncio.run(_embedder(handler).embed_query("hi"))
    assert len(calls) == 1


def test_network_error_is_retried_then_raised(monkeypatch):
    monkeypatch.setattr(embedding_edge, "_RETRY_DELAY_SECONDS", 0)
    calls = []

    def handler(request):
        calls.append(1)
        raise httpx.ConnectError("down")

    with pytest.raises(EmbeddingError):
        asyncio.run(_embedder(handler).embed_passages(["hi"]))
    assert len(calls) == 2


def test_edge_embedder_sends_region_header_only_when_configured():
    from bintu.rag.embedding_edge import EdgeFunctionEmbedder

    pinned = EdgeFunctionEmbedder("https://example.invalid", "key", region="ca-central-1")
    unpinned = EdgeFunctionEmbedder("https://example.invalid", "key")
    assert pinned._headers["x-region"] == "ca-central-1"
    assert "x-region" not in unpinned._headers


def test_passage_vectors_keep_input_order_under_concurrency():
    def handler(request):
        body = json.loads(request.content)
        vectors = []
        for text in body["texts"]:
            index = int(text.split()[1])
            vectors.append([float(index)] + [0.0] * (EMBEDDING_DIMENSIONS - 1))
        return httpx.Response(200, json={"embeddings": vectors})

    vectors = asyncio.run(_embedder(handler).embed_passages([f"text {i}" for i in range(12)]))

    assert [vector[0] for vector in vectors] == [float(i) for i in range(12)]


def test_resource_limit_546_is_retried_for_passages(monkeypatch):
    monkeypatch.setattr(embedding_edge, "_RETRY_DELAY_SECONDS", 0)
    statuses = iter([546, 200])
    calls = []

    def handler(request):
        calls.append(1)
        if next(statuses) == 546:
            return httpx.Response(546, json={"error": "resource limit"})
        return httpx.Response(200, json={"embeddings": [[0.1] * EMBEDDING_DIMENSIONS]})

    vectors = asyncio.run(_embedder(handler).embed_passages(["hello"]))
    assert len(vectors) == 1
    assert len(calls) == 2


def test_persistent_546_raises_embedding_error(monkeypatch):
    monkeypatch.setattr(embedding_edge, "_RETRY_DELAY_SECONDS", 0)

    def handler(request):
        return httpx.Response(546, json={"error": "resource limit"})

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(_embedder(handler).embed_passages(["hello"]))
    assert "546" in str(info.value)
