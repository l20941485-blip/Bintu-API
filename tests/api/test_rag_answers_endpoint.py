"""HTTP contract tests for the grounded RAG answer endpoint."""

from __future__ import annotations

from contextlib import ExitStack
from typing import ClassVar
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from bintu.access.models import AccessContext, AccessDecision
from bintu.api.routes.rag import router
from bintu.identity.models import Principal
from bintu.security.rate_limit import BurstRateLimiter
from bintu.settings import Settings

API_KEY = "rag-route-test-key"
AUTH = {"X-API-Key": API_KEY}


@pytest.fixture(autouse=True)
def _hybrid_retrieval_off(monkeypatch):
    """Keep these contract tests independent of a developer's local .env."""
    monkeypatch.setenv("RAG_HYBRID_RETRIEVAL_ENABLED", "0")


def _access_context(user_id: str = "api-key-user") -> AccessContext:
    return AccessContext(
        user_id=user_id,
        organization_id=None,
        role="personal",
        permitted_collection_ids=(),
        permitted_access_labels=(),
    )


def _principal(user_id: str = "api-key-user") -> Principal:
    return Principal(
        user_id=user_id,
        identity_type="api_key",
        scopes=("knowledge:read",),
    )


def _auth_patches(user_id: str = "api-key-user") -> ExitStack:
    stack = ExitStack()
    stack.enter_context(
        patch(
            "bintu.api.routes.rag.authenticate_principal",
            new=AsyncMock(return_value=_principal(user_id)),
        )
    )
    stack.authorize = stack.enter_context(  # type: ignore[attr-defined]
        patch(
            "bintu.api.routes.rag.authorize_access",
            new=AsyncMock(
                return_value=AccessDecision(
                    allowed=True,
                    access_context=_access_context(user_id),
                    organization_id=None,
                    collection_id=None,
                    role="personal",
                    reason=None,
                )
            ),
        )
    )
    return stack


def _supabase_with_chunks(chunks: list[dict]) -> Mock:
    supabase = Mock()

    def rpc_side_effect(name: str, payload: dict) -> Mock:
        if name == "get_authorized_revision_source_text":
            source_text = "## Authentication\n\nUse an API key."
            return Mock(execute=AsyncMock(return_value=Mock(data=source_text)))
        return Mock(execute=AsyncMock(return_value=Mock(data=chunks)))

    supabase.rpc = Mock(side_effect=rpc_side_effect)
    return supabase


def _answer_chunk() -> dict:
    return {
        "chunk_id": "chunk-auth",
        "revision_id": "revision-1",
        "document_id": "12345678-1234-5678-1234-567812345678",
        "text": "## Authentication\n\nUse an API key.",
        "score": 1.0,
        "source_url": "https://example.com/original",
        "final_url": "https://example.com/final",
        "heading_path": ["Guide", "Authentication"],
        "access_labels": ["public"],
        "char_start": 19,
        "char_end": 34,
        "quote": "Use an API key.",
        "citation_origin": "exact_source_span",
    }


@pytest.fixture
def client():
    settings = Settings(
        api_key=API_KEY,
        require_auth=True,
        rate_limit_requests=1000,
    )
    app = FastAPI()
    app.state.settings = settings
    app.state.rate_limiter = BurstRateLimiter(settings)
    app.state.supabase_client = _supabase_with_chunks([_answer_chunk()])
    app.include_router(router)

    with TestClient(app) as test_client:
        yield test_client


def test_answer_returns_grounded_response(client):
    with _auth_patches():
        response = client.post(
            "/api/v1/rag/answers",
            json={
                "query": "How do I use authentication?",
                "limit": 5,
                "access_labels": ["public"],
            },
            headers=AUTH,
        )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"] == "Use an API key."
    assert body["insufficient_evidence"] is False
    assert len(body["citations"]) == 1
    assert body["citations"][0]["chunk_id"] == "chunk-auth"
    assert body["citations"][0]["heading_path"] == [
        "Guide",
        "Authentication",
    ]
    assert body["citations"][0]["char_start"] == 19
    assert body["citations"][0]["char_end"] == 34
    assert body["citations"][0]["quote"] == "Use an API key."
    assert body["citations"][0]["citation_origin"] == "exact_source_span"
    assert body["citations"][0]["verification_status"] == "verified"
    assert body["abstention_reason"] is None

    client.app.state.supabase_client.rpc.assert_any_call(
        "search_authorized_rag_chunks",
        {
            "p_query": "How do I use authentication?",
            "p_limit": 5,
            "p_access_labels": [],
            "p_user_id": "api-key-user",
            "p_permitted_collection_ids": [],
            "p_organization_id": None,
            "p_document_id": None,
        },
    )
    client.app.state.supabase_client.rpc.assert_any_call(
        "get_authorized_revision_source_text",
        {
            "p_user_id": "api-key-user",
            "p_organization_id": None,
            "p_permitted_collection_ids": [],
            "p_permitted_access_labels": [],
            "p_revision_id": "revision-1",
        },
    )


def test_blank_query_is_rejected(client):
    with _auth_patches():
        response = client.post(
            "/api/v1/rag/answers",
            json={"query": "   "},
            headers=AUTH,
        )

    assert response.status_code == 422


def test_missing_knowledge_core_returns_503():
    settings = Settings(
        api_key=API_KEY,
        require_auth=True,
        rate_limit_requests=1000,
    )
    app = FastAPI()
    app.state.settings = settings
    app.state.rate_limiter = BurstRateLimiter(settings)
    app.state.supabase_client = None
    app.include_router(router)

    with TestClient(app) as client:
        with _auth_patches():
            response = client.post(
                "/api/v1/rag/answers",
                json={"query": "How do I use authentication?"},
                headers=AUTH,
            )

    assert response.status_code == 503
    assert (
        response.json()["detail"]["code"]
        == "knowledge_core_unavailable"
    )


@pytest.fixture
def mobile_client():
    settings = Settings(
        api_key=API_KEY,
        supabase_url="https://supabase.example",
        supabase_anon_key="anon-key",
        require_auth=True,
        rate_limit_requests=1000,
    )
    app = FastAPI()
    app.state.settings = settings
    app.state.rate_limiter = BurstRateLimiter(settings)
    app.state.supabase_client = _supabase_with_chunks(
        [
            {
                "chunk_id": "chunk-private",
                "revision_id": "revision-1",
                "document_id": "12345678-1234-5678-1234-567812345678",
                "text": "Private onboarding steps.",
                "score": 1.0,
                "source_url": "https://example.com/original",
                "final_url": "https://example.com/final",
                "heading_path": ["Onboarding"],
                "access_labels": [],
            }
        ]
    )
    app.include_router(router)

    with TestClient(app) as test_client:
        yield test_client


def test_mobile_answer_uses_authorized_context(mobile_client):
    with _auth_patches("user-1"):
        response = mobile_client.post(
            "/api/v1/mobile/rag/answers",
            json={
                "query": "What are the onboarding steps?",
                "access_labels": [],
            },
            headers={"Authorization": "Bearer valid-session"},
        )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"] == "Private onboarding steps."
    assert body["citations"][0]["chunk_id"] == "chunk-private"

    mobile_client.app.state.supabase_client.rpc.assert_any_call(
        "search_authorized_rag_chunks",
        {
            "p_query": "What are the onboarding steps?",
            "p_limit": 5,
            "p_access_labels": [],
            "p_user_id": "user-1",
            "p_permitted_collection_ids": [],
            "p_organization_id": None,
            "p_document_id": None,
        },
    )


@pytest.fixture
def ingestion_client():
    settings = Settings(
        api_key=API_KEY,
        supabase_url="https://supabase.example",
        supabase_anon_key="anon-key",
        require_auth=True,
        rate_limit_requests=1000,
    )
    app = FastAPI()
    app.state.settings = settings
    app.state.rate_limiter = BurstRateLimiter(settings)
    app.state.supabase_client = Mock()
    app.include_router(router)

    with TestClient(app) as test_client:
        yield test_client


def test_mobile_ingest_persists_authorized_knowledge(ingestion_client):
    class Chunk:
        chunk_id = "chunk-1"
        chunk_index = 0
        chunk_sha256 = "chunk-hash-1"

    class Document:
        document_id = "12345678-1234-5678-1234-567812345678"

    class Result:
        document = Document()
        revision_id = "revision-1"
        chunks: ClassVar[list[Chunk]] = [Chunk()]

    ingestion = Mock()
    ingestion.ingest = AsyncMock(return_value=Result())

    fetched = Mock()
    fetched.final_url = "https://example.com/final"
    result = Mock(
        markdown="# Guide\n\nIntroduction.",
        content_hash="sha256:content",
        content_fingerprint="sha256:fingerprint",
        extracted_at="2026-11-21T00:00:00+00:00",
        page_title="Example Documentation",
    )

    with _auth_patches("user-1") as auth, patch(
        "bintu.api.routes.rag.fetch_and_extract",
        new=AsyncMock(return_value=(fetched, result, "none", False)),
    ), patch(
        "bintu.api.routes.rag.split_semantic_chunks",
        return_value=[Chunk()],
    ), patch(
        "bintu.api.routes.rag.RagIngestionService",
        return_value=ingestion,
    ):
        response = ingestion_client.post(
            "/api/v1/mobile/rag/ingest",
            json={
                "url": "https://example.com/docs",
                "max_tokens": 1000,
                "overlap_tokens": 0,
                "access_labels": [],
            },
            headers={"Authorization": "Bearer valid-session"},
        )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revision_id"] == "revision-1"
    assert body["chunk_count"] == 1
    assert body["chunks"][0]["chunk_id"] == "chunk-1"

    request = ingestion.ingest.await_args.args[0]
    assert request.access_context.user_id == "user-1"
    assert request.canonical_url == "https://example.com/docs"
    assert request.access_labels == ()
    assert auth.authorize.await_args.kwargs["action"] == "ingest"


def test_api_key_answer_forwards_optional_document_id(client):
    with _auth_patches():
        response = client.post(
            "/api/v1/rag/answers",
            json={
                "query": "How do I use authentication?",
                "limit": 5,
                "access_labels": ["public"],
                "document_id": "12345678-1234-5678-1234-567812345678",
            },
            headers=AUTH,
        )

    assert response.status_code == 200, response.text
    client.app.state.supabase_client.rpc.assert_any_call(
        "search_authorized_rag_chunks",
        {
            "p_query": "How do I use authentication?",
            "p_limit": 5,
            "p_access_labels": [],
            "p_user_id": "api-key-user",
            "p_permitted_collection_ids": [],
            "p_organization_id": None,
            "p_document_id": "12345678-1234-5678-1234-567812345678",
        },
    )


def test_invalid_document_id_returns_422(client):
    with _auth_patches():
        for bad in ("abc", ""):
            response = client.post(
                "/api/v1/rag/answers",
                json={"query": "q", "document_id": bad},
                headers=AUTH,
            )
            assert response.status_code == 422, (bad, response.text)


def test_valid_document_id_still_works(client):
    with _auth_patches():
        response = client.post(
            "/api/v1/rag/answers",
            json={
                "query": "How do I use authentication?",
                "document_id": "12345678-1234-5678-1234-567812345678",
            },
            headers=AUTH,
        )
    assert response.status_code == 200, response.text
