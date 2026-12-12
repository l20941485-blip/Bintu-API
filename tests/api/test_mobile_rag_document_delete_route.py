"""Contract tests for deleting a mobile user's RAG document."""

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


class FakeDeletionRepository:
    def __init__(self, deleted: bool) -> None:
        self.deleted = deleted
        self.calls = []

    async def delete_document(
        self,
        *,
        access_context: AccessContext,
        document_id: str,
    ) -> bool:
        self.calls.append(
            {
                "access_context": access_context,
                "document_id": document_id,
            }
        )
        return self.deleted


def make_client(repository: FakeDeletionRepository):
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
        "bintu.api.routes.rag.SupabaseDocumentDeletionRepository",
        return_value=repository,
    ):
        yield TestClient(app)


def test_deletes_authenticated_user_document():
    repository = FakeDeletionRepository(deleted=True)

    for client in make_client(repository):
        with _auth_patches():
            response = client.delete(
                "/api/v1/mobile/rag/documents/document-1",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 200, response.text
    body = response.json()

    assert body == {
        "document_id": "document-1",
        "deleted": True,
    }
    assert len(repository.calls) == 1
    assert repository.calls[0]["access_context"].user_id == "user-1"
    assert repository.calls[0]["document_id"] == "document-1"


def test_returns_404_for_document_not_owned_by_user():
    repository = FakeDeletionRepository(deleted=False)

    for client in make_client(repository):
        with _auth_patches():
            response = client.delete(
                "/api/v1/mobile/rag/documents/document-other",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "document_not_found"
    assert len(repository.calls) == 1
    assert repository.calls[0]["access_context"].user_id == "user-1"
    assert repository.calls[0]["document_id"] == "document-other"


def _decision(allowed: bool, reason: str | None = None) -> AccessDecision:
    return AccessDecision(
        allowed=allowed,
        access_context=_access_context() if allowed else None,
        organization_id=None,
        collection_id=None,
        role="personal",
        reason=reason,
    )


def test_delete_route_requests_delete_action():
    repository = FakeDeletionRepository(deleted=True)
    authorize = AsyncMock(return_value=_decision(True))

    for client in make_client(repository):
        with (
            _auth_patches(),
            patch("bintu.api.routes.rag.authorize_access", new=authorize),
        ):
            response = client.delete(
                "/api/v1/mobile/rag/documents/document-1",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 200, response.text
    assert authorize.await_args.kwargs["action"] == "delete"


def test_delete_route_rejects_denied_write_before_deleting():
    repository = FakeDeletionRepository(deleted=True)
    authorize = AsyncMock(
        return_value=_decision(False, "insufficient_organization_role")
    )

    for client in make_client(repository):
        with (
            _auth_patches(),
            patch("bintu.api.routes.rag.authorize_access", new=authorize),
        ):
            response = client.delete(
                "/api/v1/mobile/rag/documents/document-1",
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 403, response.text
    assert repository.calls == []
