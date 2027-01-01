from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, HTTPException, Request, status

logger = logging.getLogger(__name__)
from pydantic import BaseModel, EmailStr

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_AUTH_TIMEOUT = httpx.Timeout(timeout=15.0, connect=5.0)
_AUTH_LIMITS = httpx.Limits(max_connections=20, max_keepalive_connections=10, keepalive_expiry=30.0)
_auth_client: httpx.AsyncClient | None = None


class AuthCredentials(BaseModel):
    email: EmailStr
    password: str


def _get_auth_client() -> httpx.AsyncClient:
    global _auth_client
    if _auth_client is None or _auth_client.is_closed:
        _auth_client = httpx.AsyncClient(timeout=_AUTH_TIMEOUT, limits=_AUTH_LIMITS)
    return _auth_client


async def close_auth_client() -> None:
    global _auth_client
    if _auth_client is not None and not _auth_client.is_closed:
        await _auth_client.aclose()
    _auth_client = None


def _supabase_auth_config(request: Request) -> tuple[str, str]:
    settings = getattr(request.app.state, "settings", None)
    from bintu.settings import resolve_auth_base_url

    auth_url = resolve_auth_base_url(settings)
    custom_auth = bool((getattr(settings, "auth_url", "") or "").strip())
    supabase_anon_key = (getattr(settings, "supabase_anon_key", "") or "").strip()
    if not auth_url or not (supabase_anon_key or custom_auth):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Supabase authentication is not configured on the server.",
        )
    return auth_url, supabase_anon_key


def _extract_bearer_token(request: Request) -> str | None:
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and token.strip():
        return token.strip()
    return None


def _parse_json_body(resp: httpx.Response) -> dict:
    if not resp.content:
        return {}
    try:
        parsed = resp.json()
        return parsed if isinstance(parsed, dict) else {"data": parsed}
    except ValueError:
        return {"message": resp.text.strip()[:300]}


async def _post_supabase_auth(
    url: str,
    *,
    headers: dict[str, str],
    json_payload: dict | None = None,
    fallback_error: str,
) -> dict:
    client = _get_auth_client()
    try:
        resp = await client.post(url, headers=headers, json=json_payload)
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to reach authentication service ({type(exc).__name__}).",
        ) from exc

    data = _parse_json_body(resp)
    if resp.status_code >= 400:
        detail = (
            data.get("msg")
            or data.get("error_description")
            or data.get("message")
            or fallback_error
        )
        mapped_status = resp.status_code if 400 <= resp.status_code < 600 else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=mapped_status, detail=detail)
    return data


@router.post("/signin")
async def sign_in(payload: AuthCredentials, request: Request) -> dict:
    auth_url, anon_key = _supabase_auth_config(request)
    return await _post_supabase_auth(
        f"{auth_url}/token?grant_type=password",
        headers={"apikey": anon_key, "Content-Type": "application/json"},
        json_payload={"email": payload.email, "password": payload.password},
        fallback_error="Invalid email or password.",
    )


@router.post("/signup")
async def sign_up(payload: AuthCredentials, request: Request) -> dict:
    auth_url, anon_key = _supabase_auth_config(request)
    return await _post_supabase_auth(
        f"{auth_url}/signup",
        headers={"apikey": anon_key, "Content-Type": "application/json"},
        json_payload={"email": payload.email, "password": payload.password},
        fallback_error="Unable to create account.",
    )


@router.post("/signout")
async def sign_out(request: Request) -> dict:
    auth_url, anon_key = _supabase_auth_config(request)
    token = _extract_bearer_token(request)
    if token:
        client = _get_auth_client()
        try:
            resp = await client.post(
                f"{auth_url}/logout",
                headers={
                    "apikey": anon_key,
                    "Authorization": f"Bearer {token}",
                },
            )
        except httpx.RequestError as exc:
            logger.warning("sign_out_failed error_type=%s", type(exc).__name__)
            return {"signed_out": False}
        if resp.status_code >= 500:
            logger.warning("sign_out_failed status=%d", resp.status_code)
            return {"signed_out": False}
    return {"signed_out": True}


@router.get("/session")
async def get_session(request: Request) -> dict:
    auth_url, anon_key = _supabase_auth_config(request)
    token = _extract_bearer_token(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    client = _get_auth_client()
    try:
        resp = await client.get(
            f"{auth_url}/user",
            headers={
                "apikey": anon_key,
                "Authorization": f"Bearer {token}",
            },
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to verify session ({type(exc).__name__}).",
        ) from exc

    if resp.status_code >= 400:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")
    return {"user": _parse_json_body(resp)}
