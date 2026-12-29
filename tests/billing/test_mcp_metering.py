import asyncio
from types import SimpleNamespace

from fastapi import HTTPException
from starlette.requests import Request

from bintu.identity.service import IdentityService
from bintu.mcp import streamable
from bintu.security.api_keys import VerifiedAPIKey

KEY = "bintu_" + "a" * 43
CLIENT = object()
CALL = {"name": streamable.TOOL_NAME, "arguments": {"url": "https://example.com/"}}


def make_request(headers=None, client=CLIENT):
    app = SimpleNamespace(
        state=SimpleNamespace(
            supabase_client=client,
            rate_limiter=SimpleNamespace(check=lambda identity: None),
        )
    )
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()],
            "query_string": b"",
            "client": ("203.0.113.9", 1234),
            "app": app,
        }
    )


def patch_pipeline(monkeypatch, usage, fetch_error=None):
    async def fetch(*args, **kwargs):
        if fetch_error:
            raise fetch_error
        cached = SimpleNamespace(markdown="x", truncated=False, extracted_at=None, content_cleaning=None)
        return None, cached, "none", False

    context = SimpleNamespace(
        mode="scrape", cache_hit=False, cache_layer="none", approx_tokens=10,
        html_tokens=20, tokens_saved_estimate=10, truncated=False, limiting_factor=None,
    )

    async def run_extraction(*args, **kwargs):
        return context

    monkeypatch.setattr(streamable, "routes_common_fetch_and_extract", fetch)
    monkeypatch.setattr(streamable, "mcp_rate_limit_identity", lambda request, settings: "test")
    monkeypatch.setattr(streamable.mcp_adapter, "build_cache_economics", lambda *a, **k: {})
    monkeypatch.setattr(streamable.mcp_adapter, "run_extraction", run_extraction)
    monkeypatch.setattr(
        streamable.mcp_adapter, "build_mcp_envelope",
        lambda *a, **k: {"approx_tokens": 10, "usage": usage},
    )


def call(request):
    settings = SimpleNamespace(render_js_enabled=False)
    return asyncio.run(streamable._tools_call_result(request, settings, 1, dict(CALL)))


def principal():
    return IdentityService.principal_for_api_key(
        "u1", ("knowledge:read",), organization_id="o1", api_key_id="k1"
    )


def test_database_key_sets_principal(monkeypatch):
    async def fake(secret, repository):
        return VerifiedAPIKey("u1", ("knowledge:read",), "o1", "k1")

    monkeypatch.setattr(streamable, "verify_bintu_api_key", fake)
    monkeypatch.setattr(streamable.StorageFactory, "api_keys", lambda self: self._client)
    request = make_request({"X-API-Key": KEY})
    assert asyncio.run(streamable._database_key_accepted(request))
    stored = request.state.bintu_principal
    assert (stored.user_id, stored.organization_id, stored.api_key_id) == ("u1", "o1", "k1")


def test_customer_call_queues_one_mcp_event(monkeypatch):
    patch_pipeline(monkeypatch, {"billable_units": 42, "unit": "context_tokens"})
    request = make_request()
    request.state.bintu_principal = principal()
    result = call(request)
    assert result["result"]["isError"] is False
    event = request.state.bintu_usage_event
    assert (event.identity, event.organization_id, event.source) == ("u1", "o1", "mcp")
    assert (event.feature, event.quantity) == ("context_tokens", 42)


def test_shared_key_call_is_not_metered(monkeypatch):
    patch_pipeline(monkeypatch, {"billable_units": 42, "unit": "context_tokens"})
    request = make_request()
    call(request)
    assert not hasattr(request.state, "bintu_usage_event")


def test_failed_extraction_is_not_metered(monkeypatch):
    patch_pipeline(
        monkeypatch,
        {"billable_units": 42, "unit": "context_tokens"},
        fetch_error=HTTPException(status_code=502, detail={"code": "upstream_error"}),
    )
    request = make_request()
    request.state.bintu_principal = principal()
    assert call(request)["result"]["isError"] is True
    assert not hasattr(request.state, "bintu_usage_event")


def _quota_request(monkeypatch, result, with_principal=True):
    seen = []

    async def checker(*args):
        seen.append(args)
        return result

    request = make_request()
    request.app.state.entitlement_checker = checker
    request.app.state.settings = SimpleNamespace(
        supabase_url="http://x", supabase_service_role_key="k"
    )
    if with_principal:
        request.state.bintu_principal = principal()
    fetched = []

    async def fetch(*args, **kwargs):
        fetched.append(1)
        raise AssertionError("fetch must not run")

    patch_pipeline(monkeypatch, {})
    return request, seen, fetched, fetch


def test_exhausted_quota_returns_tool_error_before_fetch(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    request, seen, fetched, fetch = _quota_request(
        monkeypatch, {"allowed": False, "reason": "quota_exhausted"}
    )
    monkeypatch.setattr(streamable, "routes_common_fetch_and_extract", fetch)
    result = call(request)
    assert not fetched
    assert "quota" in str(result).lower()
    assert any("context_tokens" in args for args in seen)


def test_chunk_mode_checks_chunk_tokens(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    request, seen, fetched, fetch = _quota_request(
        monkeypatch, {"allowed": False, "reason": "quota_exhausted"}
    )
    monkeypatch.setattr(streamable, "routes_common_fetch_and_extract", fetch)
    chunk_call = {"name": streamable.TOOL_NAME, "arguments": {"url": "https://example.com/", "mode": "chunk"}}
    settings = SimpleNamespace(render_js_enabled=False)
    asyncio.run(streamable._tools_call_result(request, settings, 1, chunk_call))
    assert not fetched
    assert any("chunk_tokens" in args for args in seen)


def test_no_principal_skips_quota_check(monkeypatch):
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "true")
    request, seen, _, _ = _quota_request(
        monkeypatch, {"allowed": False}, with_principal=False
    )
    call(request)
    assert not seen
