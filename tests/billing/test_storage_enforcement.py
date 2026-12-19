from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.metering import enforcement


def _request(checker):
    settings = SimpleNamespace(supabase_url="http://x", supabase_service_role_key="k")
    state = SimpleNamespace(settings=settings, storage_checker=checker)
    return SimpleNamespace(app=SimpleNamespace(state=state))


def _ctx(role="personal"):
    return SimpleNamespace(user_id="u1", organization_id=None, role=role)


@pytest.mark.asyncio
async def test_blocks_when_storage_exceeded(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")

    async def checker(user_id, org_id, additional):
        assert additional == 5
        return {"allowed": False, "reason": "storage_exceeded", "used": 1, "limit": 2, "remaining": 1}

    with pytest.raises(HTTPException) as exc:
        await enforcement.enforce_storage(_request(checker), _ctx(), "hello")
    assert exc.value.status_code == 413
    assert exc.value.detail["code"] == "storage_exceeded"


@pytest.mark.asyncio
async def test_allows_when_within_limit(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")

    async def checker(*args):
        return {"allowed": True}

    await enforcement.enforce_storage(_request(checker), _ctx(), "hello")


@pytest.mark.asyncio
async def test_disabled_flag_skips_check(monkeypatch):
    monkeypatch.delenv("BINTU_ENFORCE_QUOTAS", raising=False)

    async def checker(*args):
        raise AssertionError("must not be called")

    await enforcement.enforce_storage(_request(checker), _ctx(), "hello")


@pytest.mark.asyncio
async def test_service_documents_are_unmetered(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")

    async def checker(*args):
        raise AssertionError("must not be called")

    await enforcement.enforce_storage(_request(checker), _ctx("service"), "hello")


@pytest.mark.asyncio
async def test_check_failure_fails_open(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")

    async def checker(*args):
        raise RuntimeError("supabase down")

    await enforcement.enforce_storage(_request(checker), _ctx(), "hello")
