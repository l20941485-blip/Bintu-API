from __future__ import annotations

import unittest
from datetime import UTC, datetime

from bintu.billing.models import EntitlementDecision
from bintu.billing.service import BillingService
from bintu.metering.models import UsageEvent


class FakeBillingRepository:
    def __init__(self) -> None:
        self.events: list[UsageEvent] = []

    async def check_entitlement(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        feature: str,
    ) -> EntitlementDecision:
        return EntitlementDecision(
            allowed=True,
            reason="within_limit",
            organization_id=organization_id,
            feature=feature,
            remaining=3,
            limit=10,
        )

    async def record_usage(self, event: UsageEvent) -> None:
        self.events.append(event)


class BillingServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_checks_entitlement_and_records_usage(self) -> None:
        repository = FakeBillingRepository()
        service = BillingService(repository)
        event = UsageEvent(
            identity="user-1",
            source="mcp",
            feature="knowledge",
            quantity=1,
            occurred_at=datetime.now(UTC),
        )

        decision = await service.check_entitlement(
            user_id="user-1",
            organization_id=None,
            feature="knowledge",
        )
        await service.record_usage(event)

        self.assertTrue(decision.allowed)
        self.assertEqual(decision.remaining, 3)
        self.assertEqual(repository.events, [event])
