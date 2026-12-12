"""Audit-owned event contract."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

POLICY_VERSION = "2026-12-12.1"

AuditOutcome = Literal["allowed", "denied"]
ActorType = Literal["user", "api_key", "service", "anonymous"]


@dataclass(frozen=True)
class AuditEvent:
    actor_user_id: str
    actor_type: ActorType
    action: str
    outcome: AuditOutcome
    reason: str
    occurred_at: datetime
    organization_id: str | None = None
    collection_id: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    detail: Mapping[str, Any] = field(default_factory=dict)
    policy_version: str = POLICY_VERSION

    def __post_init__(self) -> None:
        if not self.actor_user_id.strip():
            raise ValueError("actor_user_id must not be blank")
        if not self.action.strip():
            raise ValueError("action must not be blank")
        if self.outcome not in ("allowed", "denied"):
            raise ValueError("outcome must be allowed or denied")
        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware")

    @classmethod
    def now(cls, **kwargs: Any) -> AuditEvent:
        return cls(occurred_at=datetime.now(UTC), **kwargs)
