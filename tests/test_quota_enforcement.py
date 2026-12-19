import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.metering.enforcement import enforce_entitlement

PRINCIPAL = SimpleNamespace(user_id="u", organization_id=None)


def _req(result):
    async def checker(*_):
        return result

    state = SimpleNamespace(
        entitlement_checker=checker,
        settings=SimpleNamespace(supabase_url="http://x", supabase_service_role_key="k"),
    )
    return SimpleNamespace(app=SimpleNamespace(state=state))


def test_blocks_when_exhausted(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    req = _req({"allowed": False, "reason": "quota_exhausted"})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(enforce_entitlement(req, PRINCIPAL, "context_tokens"))
    assert exc.value.status_code == 429


def test_allows_within_limit(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    asyncio.run(enforce_entitlement(_req({"allowed": True}), PRINCIPAL, "context_tokens"))


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("BINTU_ENFORCE_QUOTAS", raising=False)
    asyncio.run(enforce_entitlement(_req({"allowed": False}), PRINCIPAL, "context_tokens"))
