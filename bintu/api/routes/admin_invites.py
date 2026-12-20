"""Organization creation and email invitations for the Bintu admin API."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import secrets
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from bintu.api.routes.admin import _client, _exec, _member_row, admin_principal
from bintu.identity.models import Principal
from bintu.security.auth import verify_supabase_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/v1", tags=["admin"])

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
INVITER_ROLES = frozenset({"owner", "admin"})


class CreateOrganizationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)


class InviteRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)
    role: Literal["admin", "member", "viewer"] = "member"


class AcceptInviteRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    token: str = Field(min_length=20, max_length=200)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _error(code: int, name: str, message: str) -> HTTPException:
    return HTTPException(status_code=code, detail={"code": name, "message": message})


async def verified_email(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> str:
    return await asyncio.to_thread(verify_supabase_email, request, request.app.state.settings)


async def _require_inviter(request: Request, organization_id: UUID, user_id: str) -> str:
    member = await _member_row(request, organization_id, user_id)
    if member is None:
        raise _error(status.HTTP_404_NOT_FOUND, "organization_not_found", "Organization not found.")
    if member["role"] not in INVITER_ROLES:
        raise _error(
            status.HTTP_403_FORBIDDEN,
            "insufficient_role",
            "Your role does not allow this action.",
        )
    return str(member["role"])


@router.post("/organizations", status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: CreateOrganizationRequest,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    try:
        response = await _exec(
            _client(request).rpc(
                "create_organization",
                {"p_name": payload.name, "p_user_id": principal.user_id},
            )
        )
    except Exception as exc:
        if "Organization limit reached" in str(exc):
            raise _error(
                status.HTTP_409_CONFLICT,
                "organization_limit",
                "You have reached the organization limit.",
            ) from exc
        raise
    logger.info("admin_organization_created actor=%s org=%s", principal.user_id, response.data)
    return {"id": str(response.data), "name": payload.name, "role": "owner"}


@router.post("/organizations/{organization_id}/invites", status_code=status.HTTP_201_CREATED)
async def create_invite(
    organization_id: UUID,
    payload: InviteRequest,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    await _require_inviter(request, organization_id, principal.user_id)
    token = secrets.token_urlsafe(32)
    try:
        response = await _exec(
            _client(request)
            .table("organization_invites")
            .insert(
                {
                    "organization_id": str(organization_id),
                    "email": payload.email.lower(),
                    "role": payload.role,
                    "token_hash": _hash_token(token),
                    "invited_by": principal.user_id,
                }
            )
        )
    except Exception as exc:
        text = str(exc).lower()
        if "organization_invites_one_pending" in text or "duplicate key" in text:
            raise _error(
                status.HTTP_409_CONFLICT,
                "invite_exists",
                "A pending invite already exists for this email.",
            ) from exc
        raise
    row = (response.data or [{}])[0]
    logger.info(
        "admin_invite_created actor=%s org=%s invite=%s role=%s",
        principal.user_id,
        organization_id,
        row.get("id"),
        payload.role,
    )
    return {
        "id": row.get("id"),
        "email": payload.email.lower(),
        "role": payload.role,
        "expires_at": row.get("expires_at"),
        "token": token,
    }


@router.get("/organizations/{organization_id}/invites")
async def list_invites(
    organization_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    await _require_inviter(request, organization_id, principal.user_id)
    response = await _exec(
        _client(request)
        .table("organization_invites")
        .select("id,email,role,expires_at,created_at")
        .eq("organization_id", str(organization_id))
        .eq("status", "pending")
        .gt("expires_at", datetime.now(UTC).isoformat())
        .order("created_at", desc=True)
    )
    return {"invites": response.data or []}


@router.delete(
    "/organizations/{organization_id}/invites/{invite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_invite(
    organization_id: UUID,
    invite_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> Response:
    await _require_inviter(request, organization_id, principal.user_id)
    response = await _exec(
        _client(request)
        .table("organization_invites")
        .update({"status": "revoked"})
        .eq("id", str(invite_id))
        .eq("organization_id", str(organization_id))
        .eq("status", "pending")
    )
    if not response.data:
        raise _error(status.HTTP_404_NOT_FOUND, "invite_not_found", "Invite not found.")
    logger.info(
        "admin_invite_revoked actor=%s org=%s invite=%s",
        principal.user_id,
        organization_id,
        invite_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/invites/accept")
async def accept_invite(
    payload: AcceptInviteRequest,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    email: Annotated[str, Depends(verified_email)],
) -> dict[str, Any]:
    try:
        response = await _exec(
            _client(request).rpc(
                "accept_organization_invite",
                {
                    "p_token_hash": _hash_token(payload.token),
                    "p_user_id": principal.user_id,
                    "p_email": email,
                },
            )
        )
    except Exception as exc:
        text = str(exc)
        if "different email" in text:
            raise _error(
                status.HTTP_403_FORBIDDEN,
                "invite_email_mismatch",
                "This invite was sent to a different email address.",
            ) from exc
        if "invalid or expired" in text:
            raise _error(
                status.HTTP_404_NOT_FOUND,
                "invite_invalid",
                "This invite is invalid or has expired.",
            ) from exc
        raise
    logger.info("admin_invite_accepted actor=%s org=%s", principal.user_id, response.data)
    return {"organization_id": str(response.data)}
