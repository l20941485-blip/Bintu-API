from __future__ import annotations

import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)

_STATUS = {"quota_exhausted": 429, "subscription_required": 402, "feature_not_entitled": 403}


from bintu.security.environment import is_production


def entitlement_fail_closed() -> bool:
    explicit = os.environ.get("BINTU_ENTITLEMENT_FAIL_MODE", "")
    value = explicit.strip().lower()
    if value == "closed":
        return True
    if value == "open":
        return False
    return is_production()


def _unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={
            "code": "entitlement_unavailable",
            "message": "Quota service unavailable. Retry shortly.",
        },
        headers={"Retry-After": "5"},
    )


def quotas_enforced() -> bool:
    explicit = os.environ.get("BINTU_ENFORCE_QUOTAS", "").strip().lower()
    if explicit:
        return explicit in {"1", "true", "yes", "on"}
    return is_production()


async def _rpc_check(
    settings: Any, user_id: str, organization_id: str | None, feature: str
) -> dict[str, Any]:
    base = settings.supabase_url.rstrip("/")
    key = settings.supabase_service_role_key
    async with httpx.AsyncClient(timeout=3.0) as client:
        resp = await client.post(
            f"{base}/rest/v1/rpc/check_bintu_entitlement",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            json={
                "p_user_id": user_id,
                "p_organization_id": organization_id,
                "p_feature": feature,
            },
        )
        resp.raise_for_status()
        return resp.json()


async def enforce_entitlement(request: Request, principal: Any, feature: str) -> None:
    if principal is None or not quotas_enforced():
        return
    settings = request.app.state.settings
    if not (
        getattr(settings, "supabase_url", None)
        and getattr(settings, "supabase_service_role_key", None)
    ):
        if entitlement_fail_closed():
            raise _unavailable()
        logger.warning("entitlement_check_failed_open reason=service_not_configured")
        return
    org = getattr(principal, "organization_id", None)
    user_id = str(principal.user_id)
    org_id = str(org) if org else None
    check = getattr(request.app.state, "entitlement_checker", None)
    try:
        if check is not None:
            result = await check(user_id, org_id, feature)
        else:
            result = await _rpc_check(settings, user_id, org_id, feature)
    except Exception:
        logger.exception("entitlement_check_failed", extra={"feature": feature})
        if entitlement_fail_closed():
            raise _unavailable() from None
        logger.warning("entitlement_check_failed_open reason=exception")
        return
    if result.get("allowed"):
        return
    reason = result.get("reason", "quota_exhausted")
    raise HTTPException(
        status_code=_STATUS.get(reason, 429),
        detail={
            "code": "quota_exceeded" if reason == "quota_exhausted" else reason,
            "message": "Plan quota exhausted or subscription missing.",
            "limit": result.get("limit"),
            "remaining": result.get("remaining"),
            "period_end": result.get("period_end"),
        },
    )


_STORAGE_STATUS = 413


async def _rpc_storage_check(
    settings: Any, user_id: str, organization_id: str | None, additional_bytes: int
) -> dict[str, Any]:
    base = settings.supabase_url.rstrip("/")
    key = settings.supabase_service_role_key
    async with httpx.AsyncClient(timeout=3.0) as client:
        resp = await client.post(
            f"{base}/rest/v1/rpc/check_bintu_storage",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            json={
                "p_user_id": user_id,
                "p_organization_id": organization_id,
                "p_additional_bytes": additional_bytes,
            },
        )
        resp.raise_for_status()
        return resp.json()


async def enforce_storage(request: Request, access_context: Any, text: str) -> None:
    if access_context is None or not quotas_enforced():
        return
    if getattr(access_context, "role", None) in {"service", "public"}:
        return
    user_id = getattr(access_context, "user_id", None)
    if not user_id:
        return
    settings = request.app.state.settings
    if not (
        getattr(settings, "supabase_url", None)
        and getattr(settings, "supabase_service_role_key", None)
    ):
        if entitlement_fail_closed():
            raise _unavailable()
        logger.warning("entitlement_check_failed_open reason=service_not_configured")
        return
    org = getattr(access_context, "organization_id", None)
    org_id = str(org) if org else None
    additional = len((text or "").encode("utf-8"))
    check = getattr(request.app.state, "storage_checker", None)
    try:
        if check is not None:
            result = await check(str(user_id), org_id, additional)
        else:
            result = await _rpc_storage_check(settings, str(user_id), org_id, additional)
    except Exception:
        logger.exception("storage_check_failed")
        if entitlement_fail_closed():
            raise _unavailable() from None
        logger.warning("entitlement_check_failed_open reason=exception")
        return
    if result.get("allowed"):
        return
    reason = result.get("reason", "storage_exceeded")
    status = {"subscription_required": 402, "feature_not_entitled": 403}.get(
        reason, _STORAGE_STATUS
    )
    raise HTTPException(
        status_code=status,
        detail={
            "code": reason,
            "message": "Storage limit reached or subscription missing.",
            "used": result.get("used"),
            "limit": result.get("limit"),
            "remaining": result.get("remaining"),
        },
    )
