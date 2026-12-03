"""Billing-owned domain types."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EntitlementDecision:
    allowed: bool
    reason: str
    organization_id: str | None
    feature: str
    remaining: int | None
    limit: int | None
