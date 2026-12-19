"""Request coordination for Bintu identity and access services."""

from __future__ import annotations

import asyncio
import hmac
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException, Request

from bintu.access.models import AccessContext, AccessDecision
from bintu.access.service import AccessService
from bintu.access.supabase import SupabaseAccessRepository
from bintu.identity.models import Principal
from bintu.identity.service import IdentityService
from bintu.identity.supabase import SupabaseAPIKeyRepository
from bintu.security.api_keys import (
    bintu_api_key_from_headers,
    verify_bintu_api_key,
)
from bintu.security.auth import (
    api_key_scheme,
    bearer_scheme,
    rate_limit_identity,
    verify_api_access,
    verify_supabase_user,
)


def require_access_context(decision: AccessDecision) -> AccessContext:
    if not decision.allowed:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "access_denied",
                "message": "Bintu access policy denied this operation.",
                "hint": decision.reason,
            },
        )
    if decision.access_context is None:
        raise RuntimeError("An allowed access decision must include its context")
    return decision.access_context


async def authenticate_principal(request: Request) -> Principal:
    principal = await _resolve_principal(request)
    request.state.bintu_principal = principal
    return principal


async def _resolve_principal(request: Request) -> Principal:
    settings = request.app.state.settings
    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if (
        separator
        and scheme.lower() == "bearer"
        and not token.strip().startswith("bintu_")
    ):
        user_id = await asyncio.to_thread(verify_supabase_user, request, settings)
        return IdentityService.principal_for_user(user_id)

    secret = bintu_api_key_from_headers(request.headers)
    client = getattr(request.app.state, "supabase_client", None)
    if secret and client is not None:
        verified = await verify_bintu_api_key(
            secret,
            SupabaseAPIKeyRepository(client),
        )
        if verified is not None:
            return IdentityService.principal_for_api_key(
                verified.user_id,
                verified.scopes,
                organization_id=verified.organization_id,
                api_key_id=verified.api_key_id,
            )
    if not secret:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "invalid_principal",
                "message": "Sign in or provide a Bintu API key.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )
    if client is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "identity_service_unavailable",
                "message": "Bintu API key verification is unavailable.",
            },
        )
    raise HTTPException(
        status_code=401,
        detail={"code": "invalid_api_key", "message": "The Bintu API key is invalid."},
        headers={"WWW-Authenticate": "ApiKey"},
    )


async def authorize_access(
    request: Request,
    principal: Principal,
    *,
    action: str = "access",
    organization_id: str | None = None,
    collection_id: str | None = None,
) -> AccessDecision:
    client = getattr(request.app.state, "supabase_client", None)
    if client is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "access_service_unavailable",
                "message": "Bintu access services are not configured.",
            },
        )
    from bintu.audit.service import AuditService
    from bintu.audit.supabase import SupabaseAuditRepository

    decision = await AccessService(SupabaseAccessRepository(client)).authorize(
        principal,
        action=action,
        organization_id=organization_id,
        collection_id=collection_id,
    )
    await AuditService(SupabaseAuditRepository(client)).record_decision(
        principal,
        decision,
        action=action,
    )
    return decision


async def authenticate_scrape_caller(
    request: Request,
    settings: Any,
    verify_shared: Callable[[Request, Any], None],
) -> Principal | None:
    """Authenticate a scrape/chunk caller; return a principal for customer keys.

    Customer ``bintu_`` keys resolve to a metered principal. Anything else
    goes through the existing shared-key check and stays unmetered.
    """
    secret = bintu_api_key_from_headers(request.headers)
    shared = getattr(settings, "api_key", None) or ""
    if not isinstance(secret, str):
        secret = ""
    if not isinstance(shared, str):
        shared = ""
    is_shared_key = bool(shared) and hmac.compare_digest(
        secret.encode("utf-8"), shared.encode("utf-8")
    )
    if secret.startswith("bintu_") and not is_shared_key:
        principal = await authenticate_principal(request)
        request.state.bintu_principal = principal
        return principal
    verify_shared(request, settings)
    return None


__all__ = [
    "api_key_scheme",
    "authenticate_principal",
    "authenticate_scrape_caller",
    "authorize_access",
    "bearer_scheme",
    "rate_limit_identity",
    "require_access_context",
    "verify_api_access",
    "verify_supabase_user",
]
