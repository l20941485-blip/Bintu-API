import asyncio
from datetime import UTC, datetime

from bintu.metering import supabase as metering_supabase
from bintu.metering.models import UsageEvent
from bintu.metering.supabase import SupabaseUsageEventRepository


def _event() -> UsageEvent:
    return UsageEvent(
        identity="u1",
        source="rest",
        feature="knowledge",
        quantity=1,
        occurred_at=datetime.now(UTC),
    )


def test_each_event_gets_a_unique_idempotency_key():
    assert _event().idempotency_key != _event().idempotency_key


def test_persist_uses_rpc_and_retries_reuse_the_same_key(monkeypatch):
    calls = []

    async def fake_rpc(client, name, params, **kwargs):
        calls.append((name, params))

    monkeypatch.setattr(metering_supabase, "execute_supabase_rpc", fake_rpc)
    repository = SupabaseUsageEventRepository(object())
    event = _event()
    asyncio.run(repository.persist(event))
    asyncio.run(repository.persist(event))

    assert [name for name, _ in calls] == ["record_bintu_usage"] * 2
    keys = {params["p_idempotency_key"] for _, params in calls}
    assert keys == {event.idempotency_key}
