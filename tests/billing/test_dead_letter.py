import asyncio
from datetime import UTC, datetime

from bintu.metering import dead_letter, replay_dead_letters
from bintu.metering.models import UsageEvent
from bintu.middleware import usage as usage_middleware

IDENTITY = "11111111-1111-1111-1111-111111111111"


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeQuery:
    def __init__(self, client, name, params):
        self.client, self.name, self.params = client, name, params

    async def execute(self):
        self.client.calls.append((self.name, self.params))
        if self.name in self.client.fail:
            raise RuntimeError("db down")
        return FakeResponse(self.client.data.get(self.name))


class FakeClient:
    def __init__(self, data=None, fail=()):
        self.data, self.fail, self.calls = data or {}, set(fail), []

    def rpc(self, name, params):
        return FakeQuery(self, name, params)


def make_event():
    return UsageEvent(
        identity=IDENTITY,
        source="rest",
        feature="context_tokens",
        quantity=7,
        occurred_at=datetime(2026, 12, 19, tzinfo=UTC),
        idempotency_key="key-1",
    )


def test_store_dead_letter_sends_original_idempotency_key():
    client = FakeClient()
    ok = asyncio.run(dead_letter.store_dead_letter(client, make_event(), reason="x"))
    name, params = client.calls[0]
    assert ok and name == "record_usage_dead_letter"
    assert params["p_idempotency_key"] == "key-1" and params["p_quantity"] == 7


def test_store_dead_letter_never_raises():
    client = FakeClient(fail=["record_usage_dead_letter"])
    assert asyncio.run(dead_letter.store_dead_letter(client, make_event(), reason="x")) is False
    assert asyncio.run(dead_letter.store_dead_letter(None, make_event(), reason="x")) is False


def test_exhausted_retries_store_dead_letter(monkeypatch):
    stored = []

    async def failing(supabase, event):
        raise RuntimeError("db down")

    async def fake_store(supabase, event, *, reason, error_type=None):
        stored.append((event.idempotency_key, reason, error_type))
        return True

    monkeypatch.setattr(usage_middleware, "RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(usage_middleware, "record_usage_event", failing)
    monkeypatch.setattr(usage_middleware, "store_dead_letter", fake_store)
    asyncio.run(usage_middleware._persist_usage(object(), make_event()))
    assert stored == [("key-1", "persistence_failed", "RuntimeError")]


def row(row_id="r1"):
    return {
        "id": row_id,
        "identity": IDENTITY,
        "organization_id": None,
        "source": "rest",
        "feature": "context_tokens",
        "quantity": 7,
        "occurred_at": "2026-12-19T00:00:00+00:00",
        "idempotency_key": "key-1",
    }


def test_replay_marks_success_and_reuses_key(monkeypatch):
    seen = []

    async def ok(supabase, event):
        seen.append(event.idempotency_key)

    monkeypatch.setattr(replay_dead_letters, "record_usage_event", ok)
    client = FakeClient(data={"list_usage_dead_letters": [row()]})
    result = asyncio.run(replay_dead_letters.replay_dead_letters(client))
    assert result == {"found": 1, "replayed": 1, "failed": 0}
    assert seen == ["key-1"]
    assert client.calls[-1][1]["p_replayed"] is True


def test_replay_marks_failure(monkeypatch):
    async def bad(supabase, event):
        raise RuntimeError("db down")

    monkeypatch.setattr(replay_dead_letters, "record_usage_event", bad)
    client = FakeClient(data={"list_usage_dead_letters": [row()]})
    result = asyncio.run(replay_dead_letters.replay_dead_letters(client))
    assert result == {"found": 1, "replayed": 0, "failed": 1}
    assert client.calls[-1][1] == {"p_id": "r1", "p_replayed": False, "p_error": "RuntimeError"}
