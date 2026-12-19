"""The upload endpoint authorizes first, ingests, audits metadata only, and rejects safely."""

from __future__ import annotations

import hashlib
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from bintu.api.routes import documents
from bintu.documents import UploadLimits
from tests.documents.test_parsers import make_docx
from tests.documents.test_workflow import CONTEXT, Limiter, Repo, Service


class RouteService(Service):
    ingested = 0

    async def ingest(self, req):
        RouteService.ingested += 1
        Service.captured = req
        return SimpleNamespace(
            revision_id="rev-1",
            document=SimpleNamespace(document_id="doc-1"),
            chunks=[
                SimpleNamespace(chunk_id=f"c{i}", chunk_index=i, chunk_sha256="h")
                for i, _ in enumerate(req.chunks)
            ],
        )


@pytest.fixture
def harness(monkeypatch):
    calls = SimpleNamespace(authorize=[], audit=[], usage=[])
    RouteService.ingested = 0

    async def fake_auth(request):
        return SimpleNamespace(user_id="u1", identity_type="user", scopes=(), api_key_id=None, organization_id=None)

    async def fake_authorize(request, principal, **kwargs):
        calls.authorize.append(kwargs)
        return SimpleNamespace(allowed=True)

    async def fake_audit(client, principal, context, **kwargs):
        calls.audit.append(kwargs)

    monkeypatch.setattr(documents, "authenticate_principal", fake_auth)
    monkeypatch.setattr(documents, "authorize_access", fake_authorize)
    monkeypatch.setattr(documents, "require_access_context", lambda decision: CONTEXT)
    monkeypatch.setattr(documents, "record_ingest_audit", fake_audit)
    monkeypatch.setattr(documents, "_queue_usage", lambda *a, **k: calls.usage.append(k))
    monkeypatch.setattr(documents, "SupabaseChunkRepository", Repo)
    monkeypatch.setattr(documents, "RagIngestionService", RouteService)
    monkeypatch.setattr(documents.routes_common, "rate_limit_identity", lambda r, s: "caller-1")
    app = FastAPI()
    app.include_router(documents.router)
    app.state.settings = SimpleNamespace()
    app.state.supabase_client = object()
    app.state.rate_limiter = Limiter()
    return TestClient(app), calls


def test_docx_upload_succeeds_and_audits_metadata_only(harness) -> None:
    client, calls = harness
    data = make_docx()
    response = client.post(
        "/api/v1/rag/documents/upload",
        files={"file": ("handbook.docx", data, "application/octet-stream")},
        data={"collection_id": "col-1"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["format"] == "docx" and body["filename"] == "handbook.docx"
    assert body["sha256"] == hashlib.sha256(data).hexdigest()
    assert body["chunk_count"] >= 1 and body["document_id"] == "doc-1"
    assert calls.authorize == [{"action": "ingest", "organization_id": None, "collection_id": "col-1"}]
    assert len(calls.audit) == 1 and len(calls.usage) == 1
    detail = calls.audit[0]["detail"]
    assert detail["format"] == "docx" and detail["source"] == "upload"
    assert "handbook" not in repr(calls.audit[0]) and "Policy Handbook" not in repr(calls.audit[0])


def test_denied_authorization_stops_before_ingestion(harness, monkeypatch) -> None:
    client, calls = harness

    async def deny(request, principal, **kwargs):
        raise HTTPException(status_code=403, detail={"code": "forbidden"})

    monkeypatch.setattr(documents, "authorize_access", deny)
    response = client.post(
        "/api/v1/rag/documents/upload",
        files={"file": ("a.txt", b"hello there", "text/plain")},
    )
    assert response.status_code == 403
    assert RouteService.ingested == 0 and not calls.audit


def test_unsupported_type_is_415_and_not_audited(harness) -> None:
    client, calls = harness
    response = client.post(
        "/api/v1/rag/documents/upload",
        files={"file": ("macro.xlsm", b"data", "application/octet-stream")},
    )
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_file_type"
    assert RouteService.ingested == 0 and not calls.audit


def test_oversized_upload_is_413(harness, monkeypatch) -> None:
    client, _ = harness
    monkeypatch.setattr(documents, "DEFAULT_LIMITS", UploadLimits(max_bytes=10))
    response = client.post(
        "/api/v1/rag/documents/upload",
        files={"file": ("a.txt", b"x" * 50, "text/plain")},
    )
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"


def test_missing_file_and_bad_chunk_form_values_are_422(harness) -> None:
    client, _ = harness
    assert client.post("/api/v1/rag/documents/upload").status_code == 422
    response = client.post(
        "/api/v1/rag/documents/upload",
        files={"file": ("a.txt", b"hello there", "text/plain")},
        data={"max_tokens": "5"},
    )
    assert response.status_code == 422
