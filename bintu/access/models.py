"""Access-owned domain types."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AccessContext:
    user_id: str
    organization_id: str | None
    role: str
    permitted_collection_ids: tuple[str, ...]
    permitted_access_labels: tuple[str, ...]


@dataclass(frozen=True)
class AccessDecision:
    allowed: bool
    reason: str
    organization_id: str | None
    collection_id: str | None
    role: str | None
    access_context: AccessContext | None
