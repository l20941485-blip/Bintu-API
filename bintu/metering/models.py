"""Metering-owned usage event contract."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class UsageEvent:
    identity: str
    source: str
    feature: str
    quantity: int
    occurred_at: datetime
    organization_id: str | None = None

    def __post_init__(self) -> None:
        if not self.identity.strip():
            raise ValueError("identity must not be blank")
        if not self.source.strip():
            raise ValueError("source must not be blank")
        if not self.feature.strip():
            raise ValueError("feature must not be blank")
        if self.quantity < 0:
            raise ValueError("quantity must not be negative")
        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware")

    @classmethod
    def now(
        cls,
        *,
        identity: str,
        source: str,
        feature: str,
        quantity: int,
        organization_id: str | None = None,
    ) -> UsageEvent:
        return cls(
            identity=identity,
            source=source,
            feature=feature,
            quantity=quantity,
            occurred_at=datetime.now(UTC),
            organization_id=organization_id,
        )
