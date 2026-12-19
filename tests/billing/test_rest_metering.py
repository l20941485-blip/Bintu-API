"""Customer keys meter /scrape/chunks and /scrape/text; shared keys do not."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from bintu.scraper.fetcher import FetchedHTML
from bintu.security.api_keys import VerifiedAPIKey
from bintu.settings import Settings
from main import create_app

URL = "https://example.com/metering"
SHARED = "shared-secret-for-tests"
CUSTOMER = "bintu_" + "m" * 43
SENTENCES = " ".join(f"Sentence {i} explains part {i} of the topic in detail." for i in range(60))
HTML = (
    "<html><body><main><h1>Guide</h1><p>Short intro.</p>"
    f"<h2>Long</h2><p>{SENTENCES}</p></main></body></html>"
).encode()
VERIFIED = VerifiedAPIKey("u1", ("scrape",), "o1", "k1")


def send(method, path, headers, *, verified=VERIFIED, **kwargs):
    document = FetchedHTML(final_url=URL, body=HTML, charset="utf-8")
    events = []

    async def fake_verify(secret, repository):
        return verified

    with (
        patch("bintu.api.scrape_adapter._enforce_robots", new=AsyncMock(return_value=None)),
        patch("bintu.api.scrape_adapter.fetch_html_document", return_value=document),
        patch("bintu.api.dependencies.verify_bintu_api_key", new=fake_verify),
        patch("bintu.api.dependencies.SupabaseAPIKeyRepository", new=lambda client: client),
        patch(
            "bintu.metering.extraction.queue_usage_event",
            side_effect=lambda request, event: events.append(event),
        ),
    ):
        app = create_app(Settings(api_key=SHARED, render_js_enabled=False))
        app.state.supabase_client = object()
        response = TestClient(app).request(method, path, headers=headers, **kwargs)
    return response, events


def chunks(headers, **kwargs):
    return send(
        "POST",
        "/api/v1/scrape/chunks",
        headers,
        params={"max_tokens": 100, "persist": "false"},
        json={"url": URL},
        **kwargs,
    )


def test_customer_key_meters_chunks():
    response, events = chunks({"X-API-Key": CUSTOMER})
    assert response.status_code == 200, response.text
    assert len(events) == 1
    event = events[0]
    assert (event.identity, event.organization_id, event.source) == ("u1", "o1", "rest")
    assert event.feature == "chunk_tokens"
    assert event.quantity == response.json()["approx_tokens"] > 0


def test_shared_key_chunks_are_not_metered():
    response, events = chunks({"X-API-Key": SHARED})
    assert response.status_code == 200, response.text
    assert events == []


def test_invalid_customer_key_is_rejected_and_not_metered():
    response, events = chunks({"X-API-Key": CUSTOMER}, verified=None)
    assert response.status_code == 401
    assert events == []


def test_customer_key_meters_scrape_text():
    response, events = send(
        "GET",
        "/api/v1/scrape/text",
        {"X-API-Key": CUSTOMER},
        params={"url": URL, "persist": "false"},
    )
    assert response.status_code == 200, response.text
    assert len(events) == 1
    usage = response.json()["usage"]
    assert events[0].feature == usage["unit"] == "context_tokens"
    assert events[0].quantity == usage["billable_units"]
