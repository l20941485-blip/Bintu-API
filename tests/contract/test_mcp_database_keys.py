"""The /mcp gate accepts active per-user database keys."""

import asyncio
from types import SimpleNamespace

from starlette.requests import Request

from bintu.mcp import streamable
from bintu.security.api_keys import VerifiedAPIKey, bintu_api_key_from_headers

KEY = "bintu_" + "a" * 43
CLIENT = object()


def request(headers, client=CLIENT):
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "query_string": b"",
            "client": ("203.0.113.9", 1234),
            "app": SimpleNamespace(state=SimpleNamespace(supabase_client=client)),
        }
    )


def patch_verify(monkeypatch, result, calls):
    async def fake(secret, repository):
        calls.append(secret)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(streamable, "verify_bintu_api_key", fake)
    monkeypatch.setattr(streamable.StorageFactory, "api_keys", lambda self: self._client)


def test_header_helper_reads_api_key_and_bintu_bearer_only():
    assert bintu_api_key_from_headers({"X-API-Key": f" {KEY} "}) == KEY
    assert bintu_api_key_from_headers({"Authorization": f"Bearer {KEY}"}) == KEY
    assert bintu_api_key_from_headers({"Authorization": "Bearer eyJhbGci"}) == ""
    assert bintu_api_key_from_headers({}) == ""


def test_active_database_key_is_accepted(monkeypatch):
    calls = []
    patch_verify(monkeypatch, VerifiedAPIKey("u1", ("knowledge:read",)), calls)
    assert asyncio.run(streamable._database_key_accepted(request({"X-API-Key": KEY})))
    assert asyncio.run(
        streamable._database_key_accepted(request({"Authorization": f"Bearer {KEY}"}))
    )
    assert calls == [KEY, KEY]


def test_unknown_or_revoked_key_is_rejected(monkeypatch):
    patch_verify(monkeypatch, None, [])
    assert not asyncio.run(streamable._database_key_accepted(request({"X-API-Key": KEY})))


def test_missing_client_or_credential_skips_lookup(monkeypatch):
    calls = []
    patch_verify(monkeypatch, VerifiedAPIKey("u1", ()), calls)
    assert not asyncio.run(
        streamable._database_key_accepted(request({"X-API-Key": KEY}, client=None))
    )
    assert not asyncio.run(streamable._database_key_accepted(request({})))
    assert calls == []


def test_lookup_failure_falls_back_instead_of_accepting(monkeypatch):
    patch_verify(monkeypatch, RuntimeError("db down"), [])
    assert not asyncio.run(streamable._database_key_accepted(request({"X-API-Key": KEY})))
