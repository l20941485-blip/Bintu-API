from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from bintu.access.models import AccessContext, AccessDecision
from bintu.api.routes import extract
from bintu.identity.models import Principal

ACCESS = AccessContext(
    user_id="user-1",
    organization_id=None,
    role="personal",
    permitted_collection_ids=(),
    permitted_access_labels=(),
)
URL = "/api/v1/mobile/scrape/text"
BODY = {"url": "https://example.com/"}
HEADERS = {"Authorization": "Bearer test"}


def _client(result):
    seen = []

    async def checker(*args):
        seen.append(args)
        return result

    app = FastAPI()
    app.include_router(extract.router)
    app.state.settings = SimpleNamespace(
        render_js_enabled=False,
        supabase_url="http://x",
        supabase_service_role_key="k",
    )
    app.state.entitlement_checker = checker
    return TestClient(app), seen


def _patches(scrape):
    principal = Principal(user_id="user-1", identity_type="user", scopes=())
    decision = AccessDecision(
        allowed=True, access_context=ACCESS, organization_id=None,
        collection_id=None, role="personal", reason=None,
    )
    return (
        patch.object(extract, "authenticate_principal", new=AsyncMock(return_value=principal)),
        patch.object(extract, "authorize_access", new=AsyncMock(return_value=decision)),
        patch.object(extract, "_scrape_text", new=scrape),
        patch.object(extract, "queue_extraction_usage"),
    )


def _run(result):
    scrape = AsyncMock(side_effect=HTTPException(status_code=418, detail="reached"))
    client, seen = _client(result)
    p1, p2, p3, p4 = _patches(scrape)
    with p1, p2, p3, p4 as queue:
        response = client.post(URL, json=BODY, headers=HEADERS)
    return response, scrape, queue, seen


def test_exhausted_quota_blocks_before_fetch(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    response, scrape, queue, seen = _run({"allowed": False, "reason": "quota_exhausted"})
    assert response.status_code == 429
    scrape.assert_not_awaited()
    queue.assert_not_called()
    assert seen


def test_allowed_quota_reaches_scrape(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    response, scrape, _, _ = _run({"allowed": True})
    assert response.status_code == 418
    scrape.assert_awaited_once()


def test_enforcement_off_ignores_exhausted(monkeypatch):
    monkeypatch.delenv("BINTU_ENFORCE_QUOTAS", raising=False)
    response, scrape, _, _ = _run({"allowed": False})
    assert response.status_code == 418
    scrape.assert_awaited_once()


def test_allowed_quota_reaches_scrape(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    response, scrape, _queue, seen = _run({"allowed": True, "reason": None})
    assert response.status_code == 418
    scrape.assert_awaited_once()
    assert seen


def test_enforcement_off_ignores_exhausted_quota(monkeypatch):
    monkeypatch.delenv("BINTU_ENFORCE_QUOTAS", raising=False)
    response, scrape, _queue, _seen = _run({"allowed": False, "reason": "quota_exhausted"})
    assert response.status_code == 418
    scrape.assert_awaited_once()


def test_checker_error_fails_open(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")

    async def boom(*args):
        raise RuntimeError("db down")

    scrape = AsyncMock(side_effect=HTTPException(status_code=418, detail="reached"))
    client, _ = _client(None)
    client.app.state.entitlement_checker = boom
    p1, p2, p3, p4 = _patches(scrape)
    with p1, p2, p3, p4:
        response = client.post(URL, json=BODY, headers=HEADERS)
    assert response.status_code == 418
    scrape.assert_awaited_once()
