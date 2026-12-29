"""Usage policy and event handling for Bintu metering.

This module owns usage intent, event scheduling, and the service boundary between request handling and Supabase persistence.

Important boundaries, invariants, and compatibility notes are documented here so the module stays focused on its owned behavior without drifting into unrelated routing or storage concerns.
"""

from starlette.requests import Request

from bintu.integrations.supabase import DATABASE_TIMEOUT_SECONDS
from bintu.metering.models import UsageEvent
from bintu.metering.supabase import SupabaseUsageEventRepository
from bintu.storage.factory import StorageFactory


def queue_usage_event(request: Request, event: UsageEvent) -> None:
    request.state.bintu_usage_event = event


async def record_usage_event(supabase, event: UsageEvent) -> None:
    await MeteringService(
        StorageFactory(supabase).usage_events(),
        timeout_seconds=DATABASE_TIMEOUT_SECONDS,
    ).record(event)


class MeteringService:
    def __init__(
        self,
        repository: SupabaseUsageEventRepository,
        *,
        timeout_seconds: float = DATABASE_TIMEOUT_SECONDS,
    ) -> None:
        self._repository = repository
        self._timeout_seconds = timeout_seconds

    async def record(self, event: UsageEvent) -> None:
        import asyncio

        await asyncio.wait_for(
            self._repository.persist(event),
            timeout=self._timeout_seconds,
        )
