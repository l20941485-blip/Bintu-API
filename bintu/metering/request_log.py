"""Per-request activity log for the dashboard (metadata only, never content)."""

from __future__ import annotations

import asyncio
import inspect
import logging
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlsplit

from starlette.requests import Request

from bintu.metering.models import UsageEvent

logger = logging.getLogger("bintu.request_log")

LOG_TIMEOUT_SECONDS = 2.0
MAX_TARGET_HOST_LENGTH = 253


@dataclass(frozen=True)
class RequestLogEntry:
    user_id: str
    method: str
    endpoint: str
    status_code: int
    latency_ms: int
    request_id: str | None = None
    organization_id: str | None = None
    api_key_id: str | None = None
    source: str | None = None
    feature: str | None = None
    quantity: int | None = None
    cache_hit: bool = False
    target_host: str | None = None


def set_request_target(request: Request, url: str) -> None:
    """Remember only the hostname of the requested URL, never its path or query."""
    try:
        host = urlsplit(url).hostname
    except ValueError:
        return
    state = getattr(request, "state", None)
    if host and state is not None:
        state.bintu_target_host = host[:MAX_TARGET_HOST_LENGTH]


def build_request_log(
    request: Request,
    status_code: int,
    event: UsageEvent | None,
    latency_ms: int,
) -> RequestLogEntry | None:
    principal = getattr(request.state, "bintu_principal", None)
    user_id = event.identity if event else getattr(principal, "user_id", None)
    if not isinstance(user_id, str) or not user_id.strip():
        return None
    route = request.scope.get("route")
    endpoint = getattr(route, "path", None) or request.url.path
    api_key_id = (
        getattr(principal, "api_key_id", None)
        if getattr(principal, "identity_type", None) == "api_key"
        else None
    )
    request_id = getattr(request.state, "request_id", None)
    host = getattr(request.state, "bintu_target_host", None)
    return RequestLogEntry(
        user_id=user_id,
        method=request.method,
        endpoint=endpoint,
        status_code=status_code,
        latency_ms=max(latency_ms, 0),
        request_id=request_id if isinstance(request_id, str) else None,
        organization_id=(
            event.organization_id if event else getattr(principal, "organization_id", None)
        ),
        api_key_id=api_key_id,
        source=event.source if event else None,
        feature=event.feature if event else None,
        quantity=event.quantity if event else None,
        cache_hit=bool(event and event.feature.endswith("_cached")),
        target_host=host if isinstance(host, str) else None,
    )


async def record_request_log(supabase: Any, entry: RequestLogEntry) -> None:
    """Best-effort insert; failures are logged and never raised."""

    async def _write() -> None:
        result = supabase.table("request_log").insert(asdict(entry)).execute()
        if inspect.isawaitable(result):
            await result

    try:
        await asyncio.wait_for(_write(), timeout=LOG_TIMEOUT_SECONDS)
    except Exception as error:
        logger.warning("request_log_write_failed error_type=%s", type(error).__name__)
