"""Queue one usage event for a successful extraction."""

from __future__ import annotations

from typing import Any

from starlette.requests import Request

from bintu.metering.models import UsageEvent
from bintu.metering.service import queue_usage_event


def _field(usage: Any, name: str) -> Any:
    if isinstance(usage, dict):
        return usage.get(name)
    return getattr(usage, name, None)


def queue_extraction_usage(
    request: Request,
    usage: Any,
    *,
    identity: str,
    organization_id: str | None,
    source: str,
) -> bool:
    unit = _field(usage, "unit")
    units = _field(usage, "billable_units")
    if not isinstance(unit, str) or not unit.strip():
        return False
    if isinstance(units, bool) or not isinstance(units, int) or units < 0:
        return False
    cached = _field(usage, "cache_credit_applied") is True
    queue_usage_event(
        request,
        UsageEvent.now(
            identity=identity,
            organization_id=organization_id,
            source=source,
            feature=f"{unit}_cached" if cached else unit,
            quantity=units,
        ),
    )
    return True
