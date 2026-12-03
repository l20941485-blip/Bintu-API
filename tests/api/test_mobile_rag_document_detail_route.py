"""Contract tests for inspecting a mobile user's RAG document."""

from __future__ import annotations

from contextlib import ExitStack
from unittest.mock import AsyncMock, Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from bintu.access.models import AccessContext, AccessDecision
from bintu.api.routes.rag import router
from bintu.identity.models import Principal
from bintu.security.rate_limit import BurstRateLimiter
from bintu.settings import Settings


def _access_context() -> AccessContext:
    return AccessContext(
        user_id="user-1",
        organization_id=None,
        role="personal",
        permitted_collection_ids=(),
        permitted_access_labels=(),
    )


def _auth_patches() -> ExitStack:
    stack = ExitStack()
    stack.enter_context(
        patch(
            "bintu.api.routes.rag.authenticate_principal",
            new=AsyncMock(
                return_value=Principal(
                    user_id="user-1",
                    identity_type="user",
                    scopes=(),
                )
            ),
        )
    )
    stack.enter_context(
        patch(
            "bintu.api.routes.rag.authorize_access",
            new=AsyncMock(
                return_value=AccessDecision(
                    allowed=True,
                    access_context=_access_context(),
                    organization_id=None,
                    collection_id=None,
                    role="personal",
                    reason=None,
                )
            ),
        )
    )
    return stack


class FakeDetailRepository:
    def __init__(self, details) -> None:
        self._details = details
        self.calls = []

    async def get_document_details(
        self,
        *,
        access_context: AccessContext,
        document_id: str,
    ):
        self.calls.append(
            {
                "access_context": access_context,
                "document_id": document_id,
            }
        )
        return self._details


def make_client(repository: FakeDetailRepository):
    settings = Settings(
        api_key="rag-route-test-key",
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

    with patch(
        "bintu.api.routes.rag.SupabaseDocumentDetailRepository",
        return_value=repository,
    ):
        yield TestClient(app)


def make_details():
    return {
        "document": {
            "document_id": "document-1",
            "canonical_url": "https://example.com/article",
            "title": "Example Article",
            "source_type": "web",
            "created_at": "2026-11-21T00:00:00Z",
            "updated_at": "2026-11-21T00:00:00Z",
        },
        "revision": {
            "revision_id": "revision-1",
            "source_url": "https://example.com/article",
            "final_url": "https://example.com/article",
            "extracted_at": "2026-11-21T00:00:00Z",
            "status": "active",
        },
        "chunks": [
            {
                "chunk_id": "chunk-1",
                "chunk_index": 0,
                "heading_path": ["Introduction"],
                "preview": "This article explains the product.",
            }
        ],
    }


def test_returns_document_details_for_owner():
    repository = FakeDetailRepository(make_details())

    for client in make_client(repository):
        with _auth_patches():
            response = client.get(
                "/api/v1/mobile/rag/documents/document-1",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 200, response.text
    body = response.json()

    assert body["document"]["document_id"] == "document-1"
    assert body["revision"]["revision_id"] == "revision-1"
    assert body["chunk_count"] == 1
    assert body["chunks"][0]["chunk_id"] == "chunk-1"
    assert body["chunks"][0]["preview"] == (
        "This article explains the product."
    )

    assert len(repository.calls) == 1
    assert repository.calls[0]["access_context"].user_id == "user-1"
    assert repository.calls[0]["document_id"] == "document-1"


def test_returns_404_for_document_not_owned_by_user():
    repository = FakeDetailRepository(None)

    for client in make_client(repository):
        with _auth_patches():
            response = client.get(
                "/api/v1/mobile/rag/documents/document-other",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "document_not_found"
    assert len(repository.calls) == 1
    assert repository.calls[0]["access_context"].user_id == "user-1"
    assert repository.calls[0]["document_id"] == "document-other"
