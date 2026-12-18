"""Persistence coordinator for explicitly queued usage events."""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from bintu.metering.models import UsageEvent
from bintu.metering.service import record_usage_event

logger = logging.getLogger("bintu.metering")

PERSIST_ATTEMPTS = 2
RETRY_DELAY_SECONDS = 0.2


def _dead_letter(event: UsageEvent) -> str:
    return json.dumps(
        {
            "idempotency_key": event.idempotency_key,
            "identity": event.identity,
            "organization_id": event.organization_id,
            "source": event.source,
            "feature": event.feature,
            "quantity": event.quantity,
            "occurred_at": event.occurred_at.isoformat(),
        },
        sort_keys=True,
    )


class UsageMeteringMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        event = getattr(request.state, "bintu_usage_event", None)
        if not isinstance(event, UsageEvent):
            return response

        supabase = getattr(request.app.state, "supabase_client", None)
        if supabase is None:
            logger.error(
                "usage_event_dead_letter reason=database_unavailable event=%s",
                _dead_letter(event),
            )
            return response

        for attempt in range(1, PERSIST_ATTEMPTS + 1):
            try:
                await record_usage_event(supabase, event)
                return response
            except Exception as error:
                logger.warning(
                    "usage_event_persistence_failed attempt=%s feature=%s error_type=%s",
                    attempt,
                    event.feature,
                    type(error).__name__,
                )
                if attempt < PERSIST_ATTEMPTS:
                    await asyncio.sleep(RETRY_DELAY_SECONDS)

        logger.error(
            "usage_event_dead_letter reason=persistence_failed event=%s",
            _dead_letter(event),
        )
        return response
