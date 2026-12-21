import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.metering.enforcement import enforce_entitlement, enforce_storage


def _request(checker_name, checker):
    settings = SimpleNamespace(supabase_url="https://x.supabase.co", supabase_service_role_key="k")
    state = SimpleNamespace(settings=settings, **{checker_name: checker})
    return SimpleNamespace(app=SimpleNamespace(state=state))


async def _boom(*args):
    raise RuntimeError("down")


PRINCIPAL = SimpleNamespace(user_id="u1", organization_id=None)
ACCESS = SimpleNamespace(user_id="u1", organization_id=None, role="user")


@pytest.fixture(autouse=True)
def _quotas(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "1")


def test_entitlement_fails_open_by_default(monkeypatch):
    monkeypatch.delenv("BINTU_ENTITLEMENT_FAIL_MODE", raising=False)
    asyncio.run(enforce_entitlement(_request("entitlement_checker", _boom), PRINCIPAL, "rag.answer"))


def test_entitlement_fails_closed(monkeypatch):
    monkeypatch.setenv("BINTU_ENTITLEMENT_FAIL_MODE", "closed")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(enforce_entitlement(_request("entitlement_checker", _boom), PRINCIPAL, "rag.answer"))
    assert exc.value.status_code == 503
    assert exc.value.headers["Retry-After"] == "5"


def test_storage_fails_open_by_default(monkeypatch):
    monkeypatch.delenv("BINTU_ENTITLEMENT_FAIL_MODE", raising=False)
    asyncio.run(enforce_storage(_request("storage_checker", _boom), ACCESS, "text"))


def test_storage_fails_closed(monkeypatch):
    monkeypatch.setenv("BINTU_ENTITLEMENT_FAIL_MODE", "closed")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(enforce_storage(_request("storage_checker", _boom), ACCESS, "text"))
    assert exc.value.status_code == 503


def test_closed_mode_when_unconfigured(monkeypatch):
    monkeypatch.setenv("BINTU_ENTITLEMENT_FAIL_MODE", "closed")
    req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=SimpleNamespace(supabase_url="", supabase_service_role_key=""))))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(enforce_entitlement(req, PRINCIPAL, "rag.answer"))
    assert exc.value.status_code == 503


def test_allowed_result_passes_in_closed_mode(monkeypatch):
    monkeypatch.setenv("BINTU_ENTITLEMENT_FAIL_MODE", "closed")

    async def ok(*args):
        return {"allowed": True}

    asyncio.run(enforce_entitlement(_request("entitlement_checker", ok), PRINCIPAL, "rag.answer"))
