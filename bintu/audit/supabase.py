"""Supabase persistence for audit events."""

from __future__ import annotations

import inspect
from typing import Any

from bintu.audit.models import AuditEvent


async def _exec(query: Any) -> Any:
    result = query.execute()
    if inspect.isawaitable(result):
        return await result
    return result


class SupabaseAuditRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def persist(self, event: AuditEvent) -> None:
        await _exec(
            self._client.table("audit_events").insert(
                {
                    "occurred_at": event.occurred_at.isoformat(),
                    "actor_user_id": event.actor_user_id,
                    "actor_type": event.actor_type,
                    "action": event.action,
                    "outcome": event.outcome,
                    "reason": event.reason,
                    "organization_id": event.organization_id,
                    "collection_id": event.collection_id,
                    "resource_type": event.resource_type,
                    "resource_id": event.resource_id,
                    "detail": dict(event.detail),
                    "policy_version": event.policy_version,
                }
            )
        )
