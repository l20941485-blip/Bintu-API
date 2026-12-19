import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.reader.routes import _enforce_quota

PRINCIPAL = SimpleNamespace(user_id="u", organization_id=None)


def _req(result, principal=PRINCIPAL):
    seen = []

    async def checker(user_id, org_id, feature):
        seen.append(feature)
        return result

    state = SimpleNamespace(
        entitlement_checker=checker,
        settings=SimpleNamespace(supabase_url="http://x", supabase_service_role_key="k"),
    )
    req = SimpleNamespace(
        app=SimpleNamespace(state=state),
        state=SimpleNamespace(bintu_principal=principal),
    )
    return req, seen


def test_reader_blocks_when_exhausted(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    req, seen = _req({"allowed": False, "reason": "quota_exhausted"})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(_enforce_quota(req))
    assert exc.value.status_code == 429
    assert exc.value.detail["code"] == "quota_exceeded"
    assert seen == ["context_tokens"]


def test_reader_allows_within_limit(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    req, seen = _req({"allowed": True})
    asyncio.run(_enforce_quota(req))
    assert seen == ["context_tokens"]


def test_reader_skips_when_flag_off(monkeypatch):
    monkeypatch.delenv("BINTU_ENFORCE_QUOTAS", raising=False)
    req, seen = _req({"allowed": False})
    asyncio.run(_enforce_quota(req))
    assert seen == []
