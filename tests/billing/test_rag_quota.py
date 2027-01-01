from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from bintu.access.models import AccessContext, AccessDecision
from bintu.api.routes import rag
from bintu.identity.models import Principal

ACCESS = AccessContext(
    user_id="user-1",
    organization_id=None,
    role="personal",
    permitted_collection_ids=(),
    permitted_access_labels=(),
)
URL = "/api/v1/mobile/rag/answers"
BODY = {"query": "what is the refund policy?"}
HEADERS = {"Authorization": "Bearer test"}


def _client(checker):
    app = FastAPI()
    app.include_router(rag.router)
    app.state.settings = SimpleNamespace(
        supabase_url="http://x",
        supabase_service_role_key="k",
    )
    app.state.supabase_client = MagicMock()
    app.state.rate_limiter = MagicMock()
    app.state.entitlement_checker = checker
    return TestClient(app)


def _run(checker):
    seen = []

    async def wrapped(*args):
        seen.append(args)
        return await checker(*args)

    principal = Principal(user_id="user-1", identity_type="user", scopes=())
    decision = AccessDecision(
        allowed=True, access_context=ACCESS, organization_id=None,
        collection_id=None, role="personal", reason=None,
    )
    service = MagicMock()
    service.answer = AsyncMock(side_effect=HTTPException(status_code=418, detail="reached"))
    client = _client(wrapped)
    with (
        patch.object(rag, "authenticate_principal", new=AsyncMock(return_value=principal)),
        patch.object(rag, "authorize_access", new=AsyncMock(return_value=decision)),
        patch.object(rag.routes_common, "rate_limit_identity", return_value="id-1"),
        patch.object(rag, "build_rag_answer_service", return_value=service),
        patch.object(rag, "_queue_usage") as queue,
    ):
        response = client.post(URL, json=BODY, headers=HEADERS)
    return response, service, queue, seen


def _result(value):
    async def checker(*args):
        if isinstance(value, Exception):
            raise value
        return value

    return checker


def test_exhausted_quota_blocks_answer(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    response, service, queue, seen = _run(
        _result({"allowed": False, "reason": "quota_exhausted"})
    )
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "quota_exceeded"
    service.answer.assert_not_awaited()
    queue.assert_not_called()
    assert seen[0][2] == "rag.answer"


def test_missing_subscription_returns_402(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    response, service, _queue, _ = _run(
        _result({"allowed": False, "reason": "subscription_required"})
    )
    assert response.status_code == 402
    service.answer.assert_not_awaited()


def test_allowed_reaches_answer_service(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    response, service, _, _ = _run(_result({"allowed": True}))
    assert response.status_code == 418
    service.answer.assert_awaited_once()


def test_enforcement_off_skips_checker(monkeypatch):
    monkeypatch.delenv("BINTU_ENFORCE_QUOTAS", raising=False)
    response, _service, _, seen = _run(
        _result({"allowed": False, "reason": "quota_exhausted"})
    )
    assert response.status_code == 418
    assert not seen


def test_checker_error_fails_open(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    response, service, _, _ = _run(_result(RuntimeError("db down")))
    assert response.status_code == 418
    service.answer.assert_awaited_once()
