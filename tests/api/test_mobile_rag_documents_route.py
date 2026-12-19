"""Contract tests for listing a mobile user's RAG documents."""

from __future__ import annotations

from contextlib import ExitStack
from typing import Any, ClassVar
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


class FakeDocumentRepository:
    def __init__(self) -> None:
        self.calls = []

    async def list_documents(
        self,
        *,
        access_context: AccessContext,
        limit: int,
        offset: int,
    ):
        self.calls.append(
            {
                "access_context": access_context,
                "limit": limit,
                "offset": offset,
            }
        )

        class Document:
            document_id = "document-1"
            canonical_url = "https://example.com/article"
            title = "Example Article"
            source_type = "web"
            created_at = "2026-11-21T00:00:00Z"
            updated_at = "2026-11-21T00:00:00Z"
            revision_count = 1
            chunk_count = 7
            source_metadata: ClassVar[dict[str, Any]] = {
                "authors": ["Ada Lovelace"],
                "year": 1843,
                "doi": "10.1000/xyz123",
            }

        return [Document()], 1


def make_client(repository: FakeDocumentRepository):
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
        "bintu.api.routes.rag.SupabaseDocumentRepository",
        return_value=repository,
    ):
        yield TestClient(app)


def test_lists_only_authenticated_user_documents():
    repository = FakeDocumentRepository()

    for client in make_client(repository):
        with _auth_patches():
            response = client.get(
                "/api/v1/mobile/rag/documents?limit=20&offset=0",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 200, response.text
    body = response.json()

    assert body["total"] == 1
    assert body["limit"] == 20
    assert body["offset"] == 0
    assert len(body["documents"]) == 1
    assert body["documents"][0]["document_id"] == "document-1"
    assert body["documents"][0]["revision_count"] == 1
    assert body["documents"][0]["chunk_count"] == 7
    assert body["documents"][0]["source_metadata"] == {
        "authors": ["Ada Lovelace"],
        "year": 1843,
        "doi": "10.1000/xyz123",
    }

    assert len(repository.calls) == 1
    assert repository.calls[0]["access_context"].user_id == "user-1"
    assert repository.calls[0]["limit"] == 20
    assert repository.calls[0]["offset"] == 0


def test_rejects_invalid_limit():
    repository = FakeDocumentRepository()

    for client in make_client(repository):
        with _auth_patches():
            response = client.get(
                "/api/v1/mobile/rag/documents?limit=0",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "invalid_limit"
    assert detail["hint"] == "Pass limit between 1 and 100."
