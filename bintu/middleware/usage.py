"""Persistence coordinator for explicitly queued usage events."""

from __future__ import annotations

import logging

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from bintu.metering.models import UsageEvent
from bintu.metering.service import record_usage_event

logger = logging.getLogger("bintu.metering")


class UsageMeteringMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        event = getattr(request.state, "bintu_usage_event", None)
        if not isinstance(event, UsageEvent):
            return response

        supabase = getattr(request.app.state, "supabase_client", None)
        if supabase is None:
            logger.warning(
                "usage_event_not_persisted reason=database_unavailable feature=%s",
                event.feature,
            )
            return response

        try:
            await record_usage_event(supabase, event)
        except Exception as error:
            logger.exception(
                "usage_event_persistence_failed feature=%s error_type=%s",
                event.feature,
                type(error).__name__,
            )
        return response
