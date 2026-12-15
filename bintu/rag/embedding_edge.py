"""Embedding client for the Supabase ``embed`` Edge Function (gte-small)."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import Sequence

import httpx

from bintu.rag.hybrid import EMBEDDING_DIMENSIONS

EDGE_MODEL_NAME = "gte-small"
_BATCH_TEXTS = 1
_CONCURRENCY = 3
_ATTEMPTS = 2
_RETRYABLE_STATUS = {502, 503, 504, 546}
_RETRY_DELAY_SECONDS = 0.5


class EmbeddingError(RuntimeError):
    """Raised when the embedding service fails or returns unusable data."""


class EdgeFunctionEmbedder:
    model_name = EDGE_MODEL_NAME

    def __init__(
        self,
        supabase_url: str,
        service_role_key: str,
        *,
        function_name: str = "embed",
        timeout_seconds: float = 20.0,
        region: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        query_cache_size: int = 256,
        query_timeout_seconds: float = 4.0,
    ) -> None:
        self._url = f"{supabase_url.rstrip('/')}/functions/v1/{function_name}"
        self._headers = {
            "Authorization": f"Bearer {service_role_key}",
            "apikey": service_role_key,
            "Content-Type": "application/json",
        }
        if region:
            self._headers["x-region"] = region
        self._timeout = timeout_seconds
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None
        self._query_cache: OrderedDict[str, list[float]] = OrderedDict()
        self._query_cache_size = max(query_cache_size, 0)
        self._query_timeout = query_timeout_seconds

    async def _embed_batch(
        self,
        client: httpx.AsyncClient,
        texts: list[str],
        *,
        attempts: int = _ATTEMPTS,
        timeout: float | httpx.Timeout | httpx._client.UseClientDefault = (
            httpx.USE_CLIENT_DEFAULT
        ),
    ) -> list[list[float]]:
        response = None
        for attempt in range(attempts):
            last_attempt = attempt + 1 == attempts
            try:
                response = await client.post(
                    self._url, json={"texts": texts}, timeout=timeout
                )
            except httpx.HTTPError as exc:
                if last_attempt:
                    raise EmbeddingError(
                        f"embedding request failed: {type(exc).__name__}"
                    ) from exc
            else:
                if response.status_code not in _RETRYABLE_STATUS or last_attempt:
                    break
            await asyncio.sleep(_RETRY_DELAY_SECONDS * (attempt + 1))
        if response.status_code != 200:
            raise EmbeddingError(f"embedding function returned HTTP {response.status_code}")
        try:
            embeddings = response.json()["embeddings"]
        except (ValueError, KeyError, TypeError) as exc:
            raise EmbeddingError("embedding response was malformed") from exc
        if (
            not isinstance(embeddings, list)
            or len(embeddings) != len(texts)
            or any(
                not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSIONS
                for vector in embeddings
            )
        ):
            raise EmbeddingError("embedding response had an unexpected shape")
        return [[float(value) for value in vector] for vector in embeddings]

    async def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        client = await self._get_client()
        batches = [
            list(texts[start : start + _BATCH_TEXTS])
            for start in range(0, len(texts), _BATCH_TEXTS)
        ]
        gate = asyncio.Semaphore(_CONCURRENCY)

        async def run(batch: list[str]) -> list[list[float]]:
            async with gate:
                return await self._embed_batch(client, batch)

        results = await asyncio.gather(*(run(batch) for batch in batches))
        return [vector for part in results for vector in part]

    async def _get_client(self) -> httpx.AsyncClient:
        loop = asyncio.get_running_loop()
        client = self._client
        if client is not None and self._client_loop is loop and not client.is_closed:
            return client
        self._client = httpx.AsyncClient(
            headers=self._headers, timeout=self._timeout, transport=self._transport
        )
        self._client_loop = loop
        return self._client

    async def aclose(self) -> None:
        client, self._client, self._client_loop = self._client, None, None
        if client is not None and not client.is_closed:
            await client.aclose()

    async def embed_query(self, text: str) -> list[float]:
        key = " ".join(text.split())
        cached = self._query_cache.get(key)
        if cached is not None:
            self._query_cache.move_to_end(key)
            return list(cached)
        client = await self._get_client()
        vector = (
            await self._embed_batch(
                client, [text], attempts=1, timeout=self._query_timeout
            )
        )[0]
        if self._query_cache_size > 0:
            self._query_cache[key] = list(vector)
            while len(self._query_cache) > self._query_cache_size:
                self._query_cache.popitem(last=False)
        return vector
