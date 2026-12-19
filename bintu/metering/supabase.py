"""Persistence for Bintu usage events."""

from typing import Any

from bintu.integrations.supabase import execute_supabase_rpc
from bintu.metering.models import UsageEvent


class SupabaseUsageEventRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def persist(self, event: UsageEvent) -> None:
        await execute_supabase_rpc(
            self._client,
            "record_bintu_usage",
            {
                "p_identity": event.identity,
                "p_organization_id": event.organization_id,
                "p_source": event.source,
                "p_feature": event.feature,
                "p_quantity": event.quantity,
                "p_occurred_at": event.occurred_at.isoformat(),
                "p_idempotency_key": event.idempotency_key,
            },
        )
