"""Contract tests for refreshing a mobile user's RAG document."""

from __future__ import annotations

from contextlib import ExitStack
from typing import ClassVar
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
    stack.authorize = stack.enter_context(  # type: ignore[attr-defined]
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


class FakeIngestion:
    def __init__(self) -> None:
        self.requests = []

    async def ingest(self, request):
        self.requests.append(request)

        class Chunk:
            chunk_id = "chunk-refreshed"
            chunk_index = 0
            chunk_sha256 = "a" * 64

        class Document:
            document_id = "document-1"

        class Result:
            document = Document()
            revision_id = "revision-2"
            chunks: ClassVar[list[Chunk]] = [Chunk()]

        return Result()


class FakeExtractionResult:
    markdown = "# Updated Guide\n\nUpdated introduction."
    content_hash = "sha256:updated-content"
    content_fingerprint = "sha256:updated-fingerprint"
    extracted_at = "2026-11-21T01:00:00+00:00"
    page_title = "Updated Documentation"


class FakeDocument:
    final_url = "https://example.com/article"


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
        "chunks": [],
    }


def make_client(detail_repository: FakeDetailRepository, ingestion: FakeIngestion):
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

    with (
        patch(
            "bintu.api.routes.rag.SupabaseDocumentDetailRepository",
            return_value=detail_repository,
        ),
        patch(
            "bintu.api.routes.rag.SupabaseChunkRepository",
            return_value=Mock(),
        ),
        patch(
            "bintu.api.routes.rag.RagIngestionService",
            return_value=ingestion,
        ),
    ):
        yield TestClient(app)


def test_refreshes_owned_document():
    details = make_details()
    detail_repository = FakeDetailRepository(details)
    ingestion = FakeIngestion()
    audit = AsyncMock()

    for client in make_client(detail_repository, ingestion):
        with _auth_patches() as auth, patch(
            "bintu.api.routes.rag.record_ingest_audit",
            new=audit,
        ), patch(
            "bintu.api.routes.rag.fetch_and_extract",
            new=AsyncMock(
                return_value=(
                    FakeDocument(),
                    FakeExtractionResult(),
                    None,
                    False,
                )
            ),
        ), patch(
            "bintu.api.routes.rag.split_semantic_chunks",
            return_value=[
                Mock(
                    chunk_id="chunk-refreshed",
                    chunk_index=0,
                    chunk_sha256="a" * 64,
                )
            ],
        ):
            response = client.post(
                "/api/v1/mobile/rag/documents/document-1/refresh",
                json={
                    "max_tokens": 1000,
                    "overlap_tokens": 0,
                    "access_labels": [],
                },
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 200, response.text
    assert auth.authorize.await_args.kwargs["action"] == "refresh"
    body = response.json()

    assert body["document_id"] == "document-1"
    assert body["revision_id"] == "revision-2"
    assert body["chunk_count"] == 1
    assert body["chunks"][0]["chunk_id"] == "chunk-refreshed"

    assert len(detail_repository.calls) == 1
    assert detail_repository.calls[0]["access_context"].user_id == "user-1"
    assert detail_repository.calls[0]["document_id"] == "document-1"

    assert len(ingestion.requests) == 1
    request = ingestion.requests[0]

    assert request.access_context.user_id == "user-1"
    assert request.canonical_url == "https://example.com/article"
    assert request.access_labels == ()

    audit.assert_awaited_once()
    audit_kwargs = audit.await_args.kwargs
    assert audit_kwargs["document_id"] == "document-1"
    assert audit_kwargs["revision_id"] == "revision-2"
    assert audit_kwargs["detail"]["route"] == "mobile_refresh"
    assert audit_kwargs["detail"]["refreshed_document_id"] == "document-1"


def test_returns_404_for_document_not_owned_by_user():
    detail_repository = FakeDetailRepository(None)
    ingestion = FakeIngestion()

    for client in make_client(detail_repository, ingestion):
        with _auth_patches():
            response = client.post(
                "/api/v1/mobile/rag/documents/document-other/refresh",
                json={},
                headers={"Authorization": "Bearer valid-session"},
            )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "document_not_found"
    assert ingestion.requests == []
