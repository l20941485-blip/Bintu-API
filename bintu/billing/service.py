"""Bintu entitlement decisions and usage aggregation."""

from __future__ import annotations

from typing import Protocol

from bintu.billing.models import EntitlementDecision
from bintu.metering.models import UsageEvent


class BillingRepository(Protocol):
    async def check_entitlement(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        feature: str,
    ) -> EntitlementDecision: ...

    async def record_usage(self, event: UsageEvent) -> None: ...


class BillingService:
    def __init__(self, repository: BillingRepository) -> None:
        self._repository = repository

    async def check_entitlement(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        feature: str,
    ) -> EntitlementDecision:
        return await self._repository.check_entitlement(
            user_id=user_id,
            organization_id=organization_id,
            feature=feature,
        )

    async def record_usage(self, event: UsageEvent) -> None:
        await self._repository.record_usage(event)
