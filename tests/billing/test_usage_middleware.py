import json
import logging

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from bintu.metering.models import UsageEvent
from bintu.metering.service import queue_usage_event
from bintu.middleware import usage as usage_middleware
from bintu.middleware.usage import UsageMeteringMiddleware

CLIENT = object()


def make_app(supabase=CLIENT):
    app = FastAPI()
    app.add_middleware(UsageMeteringMiddleware)
    app.state.supabase_client = supabase

    @app.get("/work")
    def work(request: Request):
        queue_usage_event(
            request,
            UsageEvent.now(
                identity="u1",
                organization_id=None,
                source="rest",
                feature="context_tokens",
                quantity=5,
            ),
        )
        return {"ok": True}

    return app


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch):
    monkeypatch.setattr(usage_middleware, "RETRY_DELAY_SECONDS", 0)


def patch_record(monkeypatch, failures):
    calls = []

    async def fake(supabase, event):
        calls.append(event)
        if len(calls) <= failures:
            raise RuntimeError("db down")

    monkeypatch.setattr(usage_middleware, "record_usage_event", fake)
    return calls


def test_event_queued_in_route_is_persisted(monkeypatch):
    calls = patch_record(monkeypatch, failures=0)
    response = TestClient(make_app()).get("/work")
    assert response.status_code == 200
    assert len(calls) == 1 and calls[0].quantity == 5


def test_transient_failure_is_retried_with_the_same_event(monkeypatch):
    calls = patch_record(monkeypatch, failures=1)
    assert TestClient(make_app()).get("/work").status_code == 200
    assert len(calls) == 2
    assert calls[0] is calls[1]


def test_exhausted_retries_dead_letter_the_event(monkeypatch, caplog):
    calls = patch_record(monkeypatch, failures=5)
    with caplog.at_level(logging.WARNING, logger="bintu.metering"):
        response = TestClient(make_app()).get("/work")
    assert response.status_code == 200
    assert len(calls) == usage_middleware.PERSIST_ATTEMPTS
    line = next(r.getMessage() for r in caplog.records if "usage_event_dead_letter" in r.getMessage())
    payload = json.loads(line.split("event=", 1)[1])
    assert payload["idempotency_key"] == calls[0].idempotency_key
    assert payload["quantity"] == 5


def test_missing_database_dead_letters_without_calling_record(monkeypatch, caplog):
    calls = patch_record(monkeypatch, failures=0)
    with caplog.at_level(logging.WARNING, logger="bintu.metering"):
        assert TestClient(make_app(supabase=None)).get("/work").status_code == 200
    assert calls == []
    assert any("reason=database_unavailable" in r.getMessage() for r in caplog.records)
