import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from bintu.api import dependencies
from bintu.security.api_keys import VerifiedAPIKey

CUSTOMER_KEY = "bintu_" + "c" * 43
SHARED_KEY = "shared-secret"
CLIENT = object()
SETTINGS = SimpleNamespace(api_key=SHARED_KEY)


def make_request(headers):
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/scrape/text",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "query_string": b"",
            "client": ("203.0.113.9", 1234),
            "app": SimpleNamespace(state=SimpleNamespace(supabase_client=CLIENT, settings=SETTINGS)),
        }
    )


def patch_lookup(monkeypatch, result):
    async def fake(secret, repository):
        return result

    monkeypatch.setattr(dependencies, "verify_bintu_api_key", fake)
    monkeypatch.setattr("bintu.storage.StorageFactory.api_keys", lambda self: self._client)


def run(request, verifier):
    return asyncio.run(dependencies.authenticate_scrape_caller(request, SETTINGS, verifier))


def test_customer_key_returns_metered_principal(monkeypatch):
    patch_lookup(monkeypatch, VerifiedAPIKey("u1", ("scrape",), "o1", "k1"))
    calls = []
    request = make_request({"X-API-Key": CUSTOMER_KEY})
    principal = run(request, lambda *args: calls.append(args))
    assert (principal.user_id, principal.organization_id, principal.api_key_id) == ("u1", "o1", "k1")
    assert request.state.bintu_principal is principal
    assert calls == []


def test_shared_key_uses_existing_check_and_is_unmetered(monkeypatch):
    patch_lookup(monkeypatch, None)
    calls = []
    request = make_request({"X-API-Key": SHARED_KEY})
    assert run(request, lambda *args: calls.append(args)) is None
    assert len(calls) == 1
    assert not hasattr(request.state, "bintu_principal")


def test_invalid_customer_key_is_rejected(monkeypatch):
    patch_lookup(monkeypatch, None)
    with pytest.raises(HTTPException) as error:
        run(make_request({"X-API-Key": CUSTOMER_KEY}), lambda *args: None)
    assert error.value.status_code == 401


def test_bintu_prefixed_shared_key_stays_on_shared_path(monkeypatch):
    patch_lookup(monkeypatch, None)
    settings = SimpleNamespace(api_key=CUSTOMER_KEY)
    calls = []
    request = make_request({"X-API-Key": CUSTOMER_KEY})
    result = asyncio.run(
        dependencies.authenticate_scrape_caller(request, settings, lambda *args: calls.append(args))
    )
    assert result is None and len(calls) == 1
