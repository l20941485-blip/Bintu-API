"""Admin API for the Bintu dashboard (Supabase-session authenticated)."""

from __future__ import annotations

import inspect
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from bintu.api.dependencies import authenticate_principal
from bintu.identity.models import Principal
from bintu.identity.service import IdentityService
from bintu.identity.supabase import SupabaseAPIKeyRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/v1", tags=["admin"])

MAX_ACTIVE_KEYS = 20
MAX_USAGE_DAYS = 92

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "usage_view": frozenset({"owner", "admin", "member", "viewer"}),
    "keys_list": frozenset({"owner", "admin", "member"}),
    "keys_manage": frozenset({"owner", "admin"}),
    "plan_manage": frozenset({"owner", "admin"}),
    "members_view": frozenset({"owner", "admin"}),
    "members_manage": frozenset({"owner"}),
    "requests_view": frozenset({"owner", "admin", "member"}),
}

Scope = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_.:*-]{1,64}$")]


class CreateKeyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    scopes: list[Scope] = Field(default_factory=list, max_length=20)
    organization_id: UUID | None = None


async def _exec(query: Any) -> Any:
    result = query.execute()
    if inspect.isawaitable(result):
        return await result
    return result


async def admin_principal(request: Request) -> Principal:
    principal = await authenticate_principal(request)
    if principal.identity_type != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "session_required",
                "message": "Admin endpoints require a signed-in session, not an API key.",
            },
        )
    return principal


def _client(request: Request) -> Any:
    client = getattr(request.app.state, "supabase_client", None)
    if client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "admin_unavailable",
                "message": "Bintu admin services are not configured.",
            },
        )
    return client


def _service(request: Request) -> IdentityService:
    return IdentityService(SupabaseAPIKeyRepository(_client(request)))


async def _require_role(
    request: Request,
    user_id: str,
    organization_id: UUID | None,
    permission: str,
) -> None:
    if organization_id is None:
        return
    response = await _exec(
        _client(request)
        .table("organization_members")
        .select("role")
        .eq("organization_id", str(organization_id))
        .eq("user_id", user_id)
    )
    rows = response.data or []
    role = rows[0].get("role") if rows else None
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "organization_not_found", "message": "Organization not found."},
        )
    if role not in ROLE_PERMISSIONS[permission]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "insufficient_role",
                "message": "Your role does not allow this action.",
            },
        )


@router.get("/keys")
async def list_keys(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    organization_id: UUID | None = None,
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, organization_id, "keys_list")
    keys = await _service(request).list_api_keys(
        user_id=principal.user_id,
        organization_id=str(organization_id) if organization_id else None,
    )
    return {"keys": keys}


@router.post("/keys", status_code=status.HTTP_201_CREATED)
async def create_key(
    payload: CreateKeyRequest,
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, payload.organization_id, "keys_manage")
    org = str(payload.organization_id) if payload.organization_id else None
    service = _service(request)
    existing = await service.list_api_keys(user_id=principal.user_id, organization_id=org)
    active = sum(1 for key in existing if not key.get("revoked_at"))
    if active >= MAX_ACTIVE_KEYS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "key_limit_reached",
                "message": f"You can have at most {MAX_ACTIVE_KEYS} active keys.",
            },
        )
    issued = await service.create_api_key(
        user_id=principal.user_id,
        name=payload.name,
        scopes=tuple(payload.scopes),
        organization_id=org,
    )
    logger.info(
        "admin_api_key_created user=%s org=%s key=%s",
        principal.user_id,
        org,
        issued.api_key_id,
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        "api_key_id": issued.api_key_id,
        "name": payload.name,
        "scopes": payload.scopes,
        "organization_id": org,
        "secret": issued.secret,
    }


@router.delete("/keys/{api_key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(
    api_key_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    organization_id: UUID | None = None,
) -> Response:
    await _require_role(request, principal.user_id, organization_id, "keys_manage")
    org = str(organization_id) if organization_id else None
    revoked = await _service(request).revoke_api_key(
        user_id=principal.user_id,
        api_key_id=str(api_key_id),
        organization_id=org,
    )
    if not revoked:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "key_not_found", "message": "No active key matched."},
        )
    logger.info(
        "admin_api_key_revoked user=%s org=%s key=%s", principal.user_id, org, api_key_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/usage")
async def usage_summary(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    days: Annotated[int, Query(ge=1, le=MAX_USAGE_DAYS)] = 30,
    organization_id: UUID | None = None,
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, organization_id, "usage_view")
    until = datetime.now(UTC) + timedelta(minutes=1)
    since = until - timedelta(days=days)
    window = {"p_from": since.isoformat(), "p_to": until.isoformat()}
    if organization_id:
        name, params = "admin_org_usage_summary", {
            "p_organization_id": str(organization_id),
            **window,
        }
    else:
        name, params = "admin_usage_summary", {"p_identity": principal.user_id, **window}
    result = await _exec(_client(request).rpc(name, params))
    return {"from": window["p_from"], "to": window["p_to"], "rows": result.data or []}


@router.get("/plan")
async def plan_status(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    organization_id: UUID | None = None,
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, organization_id, "usage_view")
    params = {
        "p_user_id": principal.user_id,
        "p_organization_id": str(organization_id) if organization_id else None,
    }
    result = await _exec(_client(request).rpc("admin_plan_status", params))
    return result.data or {}


class ChangePlanRequest(BaseModel):
    plan: Literal["free", "hobby", "standard", "scale"]
    organization_id: UUID | None = None


@router.put("/plan")
async def change_plan(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    body: ChangePlanRequest,
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, body.organization_id, "plan_manage")
    params = {
        "p_plan_name": body.plan,
        "p_user_id": None if body.organization_id else principal.user_id,
        "p_organization_id": str(body.organization_id) if body.organization_id else None,
        "p_period_days": 30,
    }
    await _exec(_client(request).rpc("assign_bintu_plan", params))
    logger.info(
        "admin_plan_changed user=%s org=%s plan=%s",
        principal.user_id,
        body.organization_id,
        body.plan,
    )
    return {"plan": body.plan}


class ChangeRoleRequest(BaseModel):
    role: Literal["owner", "admin", "member", "viewer"]


def _last_owner_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "last_owner",
            "message": "An organization must keep at least one owner.",
        },
    )


def _raise_if_last_owner(exc: Exception) -> None:
    if "at least one owner" in str(exc):
        raise _last_owner_error() from exc


async def _member_row(
    request: Request, organization_id: UUID, user_id: str
) -> dict[str, Any] | None:
    response = await _exec(
        _client(request)
        .table("organization_members")
        .select("user_id,role")
        .eq("organization_id", str(organization_id))
        .eq("user_id", user_id)
    )
    rows = response.data or []
    return rows[0] if rows else None


async def _owner_count(request: Request, organization_id: UUID) -> int:
    response = await _exec(
        _client(request)
        .table("organization_members")
        .select("user_id")
        .eq("organization_id", str(organization_id))
        .eq("role", "owner")
    )
    return len(response.data or [])


@router.get("/organizations")
async def list_my_organizations(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    client = _client(request)
    memberships = await _exec(
        client.table("organization_members")
        .select("organization_id,role")
        .eq("user_id", principal.user_id)
    )
    rows = memberships.data or []
    ids = [str(row["organization_id"]) for row in rows]
    names: dict[str, str] = {}
    if ids:
        try:
            found = await _exec(client.table("organizations").select("id,name").in_("id", ids))
            names = {str(org["id"]): org.get("name") or "" for org in found.data or []}
        except Exception:
            logger.warning("organization name lookup failed", exc_info=True)
    organizations = [
        {"id": org_id, "name": names.get(org_id) or org_id, "role": row.get("role")}
        for org_id, row in zip(ids, rows, strict=True)
    ]
    organizations.sort(key=lambda org: org["name"].lower())
    return {"organizations": organizations}


@router.get("/organizations/{organization_id}/members")
async def list_members(
    organization_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, organization_id, "members_view")
    response = await _exec(
        _client(request)
        .table("organization_members")
        .select("user_id,role,created_at")
        .eq("organization_id", str(organization_id))
        .order("created_at")
    )
    return {"members": response.data or []}


@router.patch("/organizations/{organization_id}/members/{user_id}")
async def change_member_role(
    organization_id: UUID,
    user_id: UUID,
    payload: ChangeRoleRequest,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, organization_id, "members_manage")
    target = await _member_row(request, organization_id, str(user_id))
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "member_not_found", "message": "Member not found."},
        )
    if (
        target["role"] == "owner"
        and payload.role != "owner"
        and await _owner_count(request, organization_id) <= 1
    ):
        raise _last_owner_error()
    try:
        await _exec(
            _client(request)
            .table("organization_members")
            .update({"role": payload.role})
            .eq("organization_id", str(organization_id))
            .eq("user_id", str(user_id))
        )
    except Exception as exc:
        _raise_if_last_owner(exc)
        raise
    logger.info(
        "admin_member_role_changed actor=%s org=%s member=%s role=%s",
        principal.user_id, organization_id, user_id, payload.role,
    )
    return {"user_id": str(user_id), "role": payload.role}


@router.delete(
    "/organizations/{organization_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_member(
    organization_id: UUID,
    user_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> Response:
    target_id = str(user_id)
    leaving = target_id == principal.user_id.lower()
    await _require_role(
        request,
        principal.user_id,
        organization_id,
        "usage_view" if leaving else "members_manage",
    )
    target = await _member_row(request, organization_id, target_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "member_not_found", "message": "Member not found."},
        )
    if target["role"] == "owner" and await _owner_count(request, organization_id) <= 1:
        raise _last_owner_error()
    client = _client(request)
    await _exec(
        client.table("api_keys")
        .update({"revoked_at": datetime.now(UTC).isoformat()})
        .eq("organization_id", str(organization_id))
        .eq("user_id", target_id)
        .is_("revoked_at", "null")
    )
    try:
        await _exec(
            client.table("organization_members")
            .delete()
            .eq("organization_id", str(organization_id))
            .eq("user_id", target_id)
        )
    except Exception as exc:
        _raise_if_last_owner(exc)
        raise
    logger.info(
        "admin_member_removed actor=%s org=%s member=%s",
        principal.user_id, organization_id, target_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


FEEDBACK_HOURLY_LIMIT = 10


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category: Literal["bug", "idea", "question", "other"]
    message: str = Field(min_length=3, max_length=2000)
    page: str | None = Field(default=None, max_length=200)
    organization_id: UUID | None = None


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    payload: FeedbackRequest,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, payload.organization_id, "usage_view")
    client = _client(request)
    since = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    recent = await _exec(
        client.table("feedback")
        .select("id")
        .eq("user_id", principal.user_id)
        .gte("created_at", since)
    )
    if len(recent.data or []) >= FEEDBACK_HOURLY_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "feedback_rate_limited",
                "message": "Too many feedback submissions. Please try again later.",
            },
            headers={"Retry-After": "3600"},
        )
    row: dict[str, Any] = {
        "user_id": principal.user_id,
        "category": payload.category,
        "message": payload.message,
    }
    if payload.page:
        row["page"] = payload.page
    if payload.organization_id:
        row["organization_id"] = str(payload.organization_id)
    response = await _exec(client.table("feedback").insert(row))
    rows = response.data or []
    return {"id": rows[0].get("id") if rows else None, "status": "new"}


@router.get("/feedback")
async def list_own_feedback(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    response = await _exec(
        _client(request)
        .table("feedback")
        .select("id,category,message,page,status,created_at")
        .eq("user_id", principal.user_id)
        .order("created_at", desc=True)
        .limit(50)
    )
    return {"feedback": response.data or []}


@router.get("/requests")
async def list_requests(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    organization_id: UUID | None = None,
    status_class: Literal["2xx", "4xx", "5xx"] | None = None,
    endpoint: Annotated[str | None, Query(max_length=200)] = None,
    api_key_id: UUID | None = None,
    before: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, Any]:
    await _require_role(request, principal.user_id, organization_id, "requests_view")
    query = (
        _client(request)
        .table("request_log")
        .select(
            "id,occurred_at,request_id,api_key_id,source,method,endpoint,"
            "status_code,latency_ms,feature,quantity,cache_hit,target_host"
        )
    )
    if organization_id:
        query = query.eq("organization_id", str(organization_id))
    else:
        query = query.eq("user_id", principal.user_id)
    if status_class:
        low = int(status_class[0]) * 100
        query = query.gte("status_code", low).lt("status_code", low + 100)
    if endpoint:
        query = query.eq("endpoint", endpoint)
    if api_key_id:
        query = query.eq("api_key_id", str(api_key_id))
    if before:
        query = query.lt("occurred_at", before.isoformat())
    response = await _exec(query.order("occurred_at", desc=True).limit(limit))
    rows = response.data or []
    next_before = rows[-1]["occurred_at"] if len(rows) == limit else None
    return {"requests": rows, "next_before": next_before}
