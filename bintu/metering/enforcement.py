from __future__ import annotations

import logging
import os
from typing import Any

import httpx
from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)

_STATUS = {"quota_exhausted": 429, "subscription_required": 402, "feature_not_entitled": 403}


def quotas_enforced() -> bool:
    return os.environ.get("BINTU_ENFORCE_QUOTAS", "").strip().lower() in {"1", "true", "yes"}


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
