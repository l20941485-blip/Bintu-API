"""Durable store for usage events that could not be persisted."""

from __future__ import annotations

import logging

from bintu.integrations.supabase import execute_supabase_rpc
from bintu.metering.models import UsageEvent

logger = logging.getLogger("bintu.metering")


async def store_dead_letter(
    supabase,
    event: UsageEvent,
    *,
    reason: str,
    error_type: str | None = None,
) -> bool:
    """Best-effort upsert of a failed usage event. Never raises."""
    if supabase is None:
        return False
    try:
        await execute_supabase_rpc(
            supabase,
            "record_usage_dead_letter",
            {
                "p_identity": event.identity,
                "p_idempotency_key": event.idempotency_key,
                "p_organization_id": event.organization_id,
                "p_source": event.source,
                "p_feature": event.feature,
                "p_quantity": event.quantity,
                "p_occurred_at": event.occurred_at.isoformat(),
                "p_reason": reason,
                "p_error": error_type,
            },
        )
    except Exception as error:
        logger.warning("usage_dead_letter_store_failed error_type=%s", type(error).__name__)
        return False
    return True
