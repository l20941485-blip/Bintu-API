"""Persistence coordinator for queued usage events and the request log."""

from __future__ import annotations

import asyncio
import json
import logging
import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from bintu.metering.dead_letter import store_dead_letter
from bintu.metering.models import UsageEvent
from bintu.metering.request_log import build_request_log, record_request_log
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


async def _persist_usage(supabase, event: UsageEvent) -> None:
    if supabase is None:
        logger.error(
            "usage_event_dead_letter reason=database_unavailable event=%s",
            _dead_letter(event),
        )
        return

    last_error_type = None
    for attempt in range(1, PERSIST_ATTEMPTS + 1):
        try:
            await record_usage_event(supabase, event)
            return
        except Exception as error:
            last_error_type = type(error).__name__
            logger.warning(
                "usage_event_persistence_failed attempt=%s feature=%s error_type=%s",
                attempt,
                event.feature,
                last_error_type,
            )
            if attempt < PERSIST_ATTEMPTS:
                await asyncio.sleep(RETRY_DELAY_SECONDS)

    logger.error(
        "usage_event_dead_letter reason=persistence_failed event=%s",
        _dead_letter(event),
    )
    stored = await store_dead_letter(
        supabase, event, reason="persistence_failed", error_type=last_error_type
    )
    if stored:
        logger.info("usage_dead_letter_stored key=%s", event.idempotency_key)


class UsageMeteringMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        latency_ms = int((time.perf_counter() - started) * 1000)

        queued = getattr(request.state, "bintu_usage_event", None)
        event = queued if isinstance(queued, UsageEvent) else None
        supabase = getattr(request.app.state, "supabase_client", None)

        if event is not None:
            await _persist_usage(supabase, event)

        if supabase is not None:
            try:
                entry = build_request_log(request, response.status_code, event, latency_ms)
            except Exception as error:
                logger.warning("request_log_build_failed error_type=%s", type(error).__name__)
                entry = None
            if entry is not None:
                await record_request_log(supabase, entry)
        return response
