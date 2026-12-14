import pytest

from bintu.access.models import AccessContext
from bintu.rag.embedding import FakeEmbedder
from bintu.rag.supabase_retrieval import SupabaseRetrievalRepository

ROW = {
    "chunk_id": "c1",
    "revision_id": "r1",
    "document_id": "d1",
    "text": "hello",
    "score": 0.5,
    "source_url": "https://example.invalid",
}
CONTEXT = AccessContext(
    user_id="u1",
    organization_id=None,
    role="personal",
    permitted_collection_ids=(),
    permitted_access_labels=(),
)


class _Response:
    def __init__(self, data):
        self.data = data


class _Call:
    def __init__(self, client, name, params):
        self._client, self._name, self._params = client, name, params

    async def execute(self):
        self._client.calls.append((self._name, self._params))
        return _Response([ROW])


class _Client:
    def __init__(self):
        self.calls = []

    def rpc(self, name, params):
        return _Call(self, name, params)


class _BrokenEmbedder:
    model_name = "broken"

    async def embed_query(self, text):
        raise RuntimeError("embedding service down")

    async def embed_passages(self, texts):
        raise RuntimeError("embedding service down")


async def _search(repository):
    return await repository.search_chunks(query="fees", limit=3, access_context=CONTEXT)


@pytest.mark.asyncio
async def test_flag_off_uses_keyword_search_only(monkeypatch):
    monkeypatch.delenv("RAG_HYBRID_RETRIEVAL_ENABLED", raising=False)
    client = _Client()
    chunks = await _search(SupabaseRetrievalRepository(client))
    assert [name for name, _ in client.calls] == ["search_authorized_rag_chunks"]
    assert chunks[0].chunk_id == "c1"


@pytest.mark.asyncio
async def test_embedder_uses_hybrid_with_same_authorization_arguments(monkeypatch):
    monkeypatch.delenv("RAG_HYBRID_RETRIEVAL_ENABLED", raising=False)
    client = _Client()
    await _search(SupabaseRetrievalRepository(client, FakeEmbedder()))
    name, params = client.calls[0]
    assert name == "search_authorized_rag_chunks_hybrid"
    assert params["p_embedding_model"] == FakeEmbedder.model_name
    assert params["p_user_id"] == "u1"
    assert params["p_limit"] == 3
    assert "p_query_embedding" in params


@pytest.mark.asyncio
async def test_embedding_failure_falls_back_to_keyword_search(monkeypatch):
    monkeypatch.delenv("RAG_HYBRID_RETRIEVAL_ENABLED", raising=False)
    client = _Client()
    chunks = await _search(SupabaseRetrievalRepository(client, _BrokenEmbedder()))
    assert [name for name, _ in client.calls] == ["search_authorized_rag_chunks"]
    assert chunks[0].chunk_id == "c1"
