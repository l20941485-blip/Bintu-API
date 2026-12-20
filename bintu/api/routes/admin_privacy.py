"""Privacy controls for the Bintu admin API: export, deletion, audit log, policy acceptance."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from bintu.api.routes.admin import _client, _exec, _member_row, admin_principal
from bintu.identity.models import Principal

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/v1", tags=["privacy"])

MANAGER_ROLES = frozenset({"owner", "admin"})
OWNER_ROLES = frozenset({"owner"})


class AcceptPolicyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    document: Literal["terms", "privacy"]
    version: str = Field(min_length=1, max_length=40)


class DeleteAccountRequest(BaseModel):
    confirm: Literal["DELETE"]


def _error(code: int, name: str, message: str) -> HTTPException:
    return HTTPException(status_code=code, detail={"code": name, "message": message})


async def _require_role(
    request: Request, organization_id: UUID, user_id: str, allowed: frozenset[str]
) -> str:
    member = await _member_row(request, organization_id, user_id)
    if member is None:
        raise _error(status.HTTP_404_NOT_FOUND, "organization_not_found", "Organization not found.")
    if member["role"] not in allowed:
        raise _error(
            status.HTTP_403_FORBIDDEN,
            "insufficient_role",
            "Your role does not allow this action.",
        )
    return str(member["role"])


def _download(data: Any, stem: str) -> Response:
    body = json.dumps(data, indent=2, default=str)
    filename = f"{stem}-{datetime.now(UTC):%Y%m%d}.json"
    return Response(
        content=body,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/privacy/export")
async def export_my_data(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> Response:
    response = await _exec(
        _client(request).rpc("export_user_data", {"p_user_id": principal.user_id})
    )
    logger.info("privacy_user_export actor=%s", principal.user_id)
    return _download(response.data, "bintu-account-export")


@router.post("/privacy/delete-account")
async def delete_my_account(
    payload: DeleteAccountRequest,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    try:
        await _exec(_client(request).rpc("delete_account_data", {"p_user_id": principal.user_id}))
    except Exception as exc:
        if "sole_owner" in str(exc):
            raise _error(
                status.HTTP_409_CONFLICT,
                "sole_owner",
                "You are the only owner of an organization. Transfer ownership or delete it first.",
            ) from exc
        raise
    logger.info("privacy_account_deleted actor=%s", principal.user_id)
    return {"deleted": True}


@router.get("/organizations/{organization_id}/export")
async def export_organization(
    organization_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> Response:
    await _require_role(request, organization_id, principal.user_id, MANAGER_ROLES)
    response = await _exec(
        _client(request).rpc("export_organization_data", {"p_org_id": str(organization_id)})
    )
    logger.info("privacy_org_export actor=%s org=%s", principal.user_id, organization_id)
    return _download(response.data, "bintu-organization-export")


@router.delete("/organizations/{organization_id}")
async def delete_organization(
    organization_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    confirm_name: Annotated[str, Query(min_length=1, max_length=100)],
) -> dict[str, Any]:
    await _require_role(request, organization_id, principal.user_id, OWNER_ROLES)
    org = await _exec(
        _client(request)
        .table("organizations")
        .select("name")
        .eq("id", str(organization_id))
        .limit(1)
    )
    rows = org.data or []
    if not rows:
        raise _error(status.HTTP_404_NOT_FOUND, "organization_not_found", "Organization not found.")
    if str(rows[0]["name"]).strip() != confirm_name.strip():
        raise _error(
            status.HTTP_400_BAD_REQUEST,
            "confirmation_mismatch",
            "The typed name does not match the organization name.",
        )
    response = await _exec(
        _client(request).rpc("delete_organization_data", {"p_org_id": str(organization_id)})
    )
    logger.info("privacy_org_deleted actor=%s org=%s", principal.user_id, organization_id)
    return {"deleted": True, "removed": response.data or {}}


@router.get("/organizations/{organization_id}/audit-log")
async def organization_audit_log(
    organization_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> dict[str, Any]:
    await _require_role(request, organization_id, principal.user_id, MANAGER_ROLES)
    response = await _exec(
        _client(request)
        .table("audit_events")
        .select(
            "occurred_at,actor_user_id,actor_type,action,outcome,reason,"
            "resource_type,resource_id,policy_version"
        )
        .eq("organization_id", str(organization_id))
        .order("occurred_at", desc=True)
        .limit(limit)
    )
    return {"events": response.data or []}


@router.get("/privacy/acceptances")
async def list_acceptances(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    response = await _exec(
        _client(request)
        .table("policy_acceptances")
        .select("document,version,accepted_at")
        .eq("user_id", principal.user_id)
        .order("accepted_at", desc=True)
    )
    return {"acceptances": response.data or []}


@router.post("/privacy/acceptances", status_code=status.HTTP_201_CREATED)
async def accept_policy(
    payload: AcceptPolicyRequest,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    await _exec(
        _client(request)
        .table("policy_acceptances")
        .upsert(
            {
                "user_id": principal.user_id,
                "document": payload.document,
                "version": payload.version,
            },
            on_conflict="user_id,document,version",
        )
    )
    return {"document": payload.document, "version": payload.version}
