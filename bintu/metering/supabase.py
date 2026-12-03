"""Persistence for Bintu usage events."""

from typing import Any

from bintu.metering.models import UsageEvent


class SupabaseUsageEventRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def persist(self, event: UsageEvent) -> None:
        await (
            self._client.table("usage_events")
            .insert(
                {
                    "identity": event.identity,
                    "organization_id": event.organization_id,
                    "source": event.source,
                    "feature": event.feature,
                    "quantity": event.quantity,
                    "occurred_at": event.occurred_at.isoformat(),
                }
            )
            .execute()
        )
