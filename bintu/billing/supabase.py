"""Supabase boundary for Bintu entitlements and usage aggregates."""

from __future__ import annotations

from typing import Any

from bintu.billing.models import EntitlementDecision
from bintu.integrations.supabase import execute_supabase_rpc
from bintu.metering.models import UsageEvent


class SupabaseBillingRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def check_entitlement(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        feature: str,
    ) -> EntitlementDecision:
        response = await execute_supabase_rpc(
            self._client,
            "check_bintu_entitlement",
            {
                "p_user_id": user_id,
                "p_organization_id": organization_id,
                "p_feature": feature,
            },
        )
        result = response.data
        if not isinstance(result, dict):
            raise ValueError("Invalid entitlement response from Supabase")
        return EntitlementDecision(
            allowed=bool(result.get("allowed")),
            reason=str(result.get("reason", "entitlement_denied")),
            organization_id=organization_id,
            feature=feature,
            remaining=result.get("remaining")
            if isinstance(result.get("remaining"), int)
            else None,
            limit=result.get("limit")
            if isinstance(result.get("limit"), int)
            else None,
        )

    async def record_usage(self, event: UsageEvent) -> None:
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
