from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from bintu.identity.service import IdentityService
from bintu.metering.models import UsageEvent
from bintu.metering.request_log import set_request_target
from bintu.metering.service import queue_usage_event
from bintu.middleware import usage as usage_mw

USER = "11111111-1111-1111-1111-111111111111"
ORG = "22222222-2222-2222-2222-222222222222"
KEY = "44444444-4444-4444-4444-444444444444"


class FakeSupabase:
    def __init__(self, fail=False):
        self.rows = []
        self.fail = fail
        self._pending = None

    def table(self, name):
        assert name == "request_log"
        return self

    def insert(self, row):
        if self.fail:
            raise RuntimeError("db down")
        self._pending = row
        return self

    def execute(self):
        self.rows.append(self._pending)
        return SimpleNamespace(data=[self._pending])


def make_client(supabase, monkeypatch, status_code=200, queue=True):
    usage = []

    async def fake_record(client, event):
        usage.append(event)

    monkeypatch.setattr(usage_mw, "record_usage_event", fake_record)
    app = FastAPI()
    app.add_middleware(usage_mw.UsageMeteringMiddleware)
    app.state.supabase_client = supabase

    @app.post("/v1/scrape/{item}")
    async def scrape(item: str, request: Request):
        request.state.request_id = "req-1"
        request.state.bintu_principal = IdentityService.principal_for_api_key(
            USER, ("read",), organization_id=ORG, api_key_id=KEY
        )
        set_request_target(request, "https://example.com/secret/path?token=abc")
        if queue:
            queue_usage_event(
                request,
                UsageEvent.now(
                    identity=USER, source="rest", feature="context_tokens_cached",
                    quantity=42, organization_id=ORG,
                ),
            )
        return JSONResponse({"ok": True}, status_code=status_code)

    @app.get("/health")
    async def health():
        return {"ok": True}

    return TestClient(app), usage


def test_metered_request_is_logged_with_metadata_only(monkeypatch):
    db = FakeSupabase()
    client, usage = make_client(db, monkeypatch)
    assert client.post("/v1/scrape/a").status_code == 200
    row = db.rows[0]
    assert len(usage) == 1
    assert row["user_id"] == USER and row["organization_id"] == ORG
    assert row["api_key_id"] == KEY and row["request_id"] == "req-1"
    assert row["endpoint"] == "/v1/scrape/{item}" and row["method"] == "POST"
    assert row["status_code"] == 200 and row["latency_ms"] >= 0
    assert (row["feature"], row["quantity"], row["cache_hit"]) == ("context_tokens_cached", 42, True)
    assert row["target_host"] == "example.com"
    assert "/secret/path" not in str(row) and "token=abc" not in str(row)
    assert "?" not in str(row.get("target_host"))


def test_failed_request_without_usage_is_still_logged(monkeypatch):
    db = FakeSupabase()
    client, usage = make_client(db, monkeypatch, status_code=502, queue=False)
    assert client.post("/v1/scrape/a").status_code == 502
    assert usage == []
    row = db.rows[0]
    assert row["status_code"] == 502 and row["feature"] is None and row["cache_hit"] is False


def test_unauthenticated_requests_are_not_logged(monkeypatch):
    db = FakeSupabase()
    client, _ = make_client(db, monkeypatch)
    assert client.get("/health").status_code == 200
    assert db.rows == []


def test_log_write_failure_never_breaks_response_or_billing(monkeypatch):
    db = FakeSupabase(fail=True)
    client, usage = make_client(db, monkeypatch)
    assert client.post("/v1/scrape/a").status_code == 200
    assert len(usage) == 1


def test_set_request_target_keeps_only_hostname():
    request = SimpleNamespace(state=SimpleNamespace())
    set_request_target(request, "https://User:pw@Docs.Example.com:8443/a?b=c")
    assert request.state.bintu_target_host == "docs.example.com"
    bad = SimpleNamespace(state=SimpleNamespace())
    set_request_target(bad, "http://[invalid")
    assert not hasattr(bad.state, "bintu_target_host")


def _call_with_stub_request(func, url):
    import asyncio
    import contextlib
    import inspect

    def boom(identity):
        raise RuntimeError("stop after target is recorded")

    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                settings=SimpleNamespace(),
                rate_limiter=SimpleNamespace(check=boom),
            )
        ),
        state=SimpleNamespace(),
    )
    kwargs = {
        name: None
        for name, param in inspect.signature(func).parameters.items()
        if param.default is inspect.Parameter.empty
    }
    kwargs.update(request=request, url=url)
    with contextlib.suppress(Exception):
        asyncio.run(func(**kwargs))
    return request


@pytest.mark.parametrize("module_name", ["extract", "chunk"])
def test_scrape_helpers_record_only_the_target_host(module_name):
    import importlib

    module = importlib.import_module(f"bintu.api.routes.{module_name}")
    func = module._scrape_text if module_name == "extract" else module._scrape_chunks
    request = _call_with_stub_request(func, "https://Docs.Example.com/private/path?token=abc")
    assert request.state.bintu_target_host == "docs.example.com"


def test_set_request_target_tolerates_requests_without_state():
    from types import SimpleNamespace

    from bintu.metering.request_log import set_request_target

    set_request_target(SimpleNamespace(), "https://example.com/path")
