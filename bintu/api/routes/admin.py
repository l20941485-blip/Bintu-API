"""Admin API for the Bintu dashboard (Supabase-session authenticated, per user)."""

from __future__ import annotations

import inspect
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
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

Scope = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_.:*-]{1,64}$")]


class CreateKeyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    scopes: list[Scope] = Field(default_factory=list, max_length=20)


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


@router.get("/keys")
async def list_keys(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    keys = await _service(request).list_api_keys(user_id=principal.user_id)
    return {"keys": keys}


@router.post("/keys", status_code=status.HTTP_201_CREATED)
async def create_key(
    payload: CreateKeyRequest,
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> dict[str, Any]:
    service = _service(request)
    existing = await service.list_api_keys(user_id=principal.user_id)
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
    )
    logger.info("admin_api_key_created user=%s key=%s", principal.user_id, issued.api_key_id)
    response.headers["Cache-Control"] = "no-store"
    return {
        "api_key_id": issued.api_key_id,
        "name": payload.name,
        "scopes": payload.scopes,
        "secret": issued.secret,
    }


@router.delete("/keys/{api_key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(
    api_key_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
) -> Response:
    revoked = await _service(request).revoke_api_key(
        user_id=principal.user_id,
        api_key_id=str(api_key_id),
    )
    if not revoked:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "key_not_found", "message": "No active key matched."},
        )
    logger.info("admin_api_key_revoked user=%s key=%s", principal.user_id, api_key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/usage")
async def usage_summary(
    request: Request,
    principal: Annotated[Principal, Depends(admin_principal)],
    days: Annotated[int, Query(ge=1, le=MAX_USAGE_DAYS)] = 30,
) -> dict[str, Any]:
    until = datetime.now(UTC) + timedelta(minutes=1)
    since = until - timedelta(days=days)
    result = await _exec(
        _client(request).rpc(
            "admin_usage_summary",
            {
                "p_identity": principal.user_id,
                "p_from": since.isoformat(),
                "p_to": until.isoformat(),
            },
        )
    )
    return {
        "from": since.isoformat(),
        "to": until.isoformat(),
        "rows": result.data or [],
    }
