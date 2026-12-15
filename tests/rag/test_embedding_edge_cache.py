import asyncio

import httpx
import pytest

from bintu.rag.embedding_edge import EdgeFunctionEmbedder, EmbeddingError
from bintu.rag.hybrid import EMBEDDING_DIMENSIONS


def _embedder(handler, **kwargs):
    return EdgeFunctionEmbedder(
        "https://x.supabase.co", "key",
        transport=httpx.MockTransport(handler), **kwargs,
    )


def _ok(calls):
    def handler(request):
        calls.append(request)
        n = len(request.read() and __import__("json").loads(request.content)["texts"])
        return httpx.Response(200, json={"embeddings": [[0.1] * EMBEDDING_DIMENSIONS] * n})
    return handler


def test_repeated_query_makes_one_request():
    calls = []
    emb = _embedder(_ok(calls))

    async def run():
        await emb.embed_query("are backups copied?")
        await emb.embed_query("are backups copied?")
        await emb.aclose()

    asyncio.run(run())
    assert len(calls) == 1


def test_whitespace_variant_hits_cache_but_new_query_does_not():
    calls = []
    emb = _embedder(_ok(calls))

    async def run():
        await emb.embed_query("are backups  copied?")
        await emb.embed_query(" are backups copied? ")
        await emb.embed_query("who owns the account?")
        await emb.aclose()

    asyncio.run(run())
    assert len(calls) == 2


def test_failed_call_is_not_cached():
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(400)
        return httpx.Response(200, json={"embeddings": [[0.1] * EMBEDDING_DIMENSIONS]})

    emb = _embedder(handler)

    async def run():
        with pytest.raises(EmbeddingError):
            await emb.embed_query("q")
        await emb.embed_query("q")
        await emb.aclose()

    asyncio.run(run())
    assert len(calls) == 2


def test_cached_vector_is_a_copy():
    emb = _embedder(_ok([]))

    async def run():
        first = await emb.embed_query("q")
        first[0] = 99.0
        second = await emb.embed_query("q")
        await emb.aclose()
        return second

    assert asyncio.run(run())[0] == pytest.approx(0.1)


def test_cache_evicts_oldest_entry():
    calls = []
    emb = _embedder(_ok(calls), query_cache_size=1)

    async def run():
        await emb.embed_query("a")
        await emb.embed_query("b")
        await emb.embed_query("a")
        await emb.aclose()

    asyncio.run(run())
    assert len(calls) == 3


def test_usable_across_separate_event_loops():
    calls = []
    emb = _embedder(_ok(calls))
    asyncio.run(emb.embed_query("one"))
    asyncio.run(emb.embed_query("two"))
    assert len(calls) == 2


def test_query_embedding_does_not_retry_on_server_error():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(503)

    emb = _embedder(handler)

    async def run():
        with pytest.raises(EmbeddingError):
            await emb.embed_query("q")
        await emb.aclose()

    asyncio.run(run())
    assert len(calls) == 1
