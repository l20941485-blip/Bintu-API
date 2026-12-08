from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, EmailStr

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class AuthCredentials(BaseModel):
    email: EmailStr
    password: str


def _supabase_auth_config(request: Request) -> tuple[str, str]:
    settings = getattr(request.app.state, "settings", None)
    supabase_url = (getattr(settings, "supabase_url", "") or "").strip().rstrip("/")
    supabase_anon_key = (getattr(settings, "supabase_anon_key", "") or "").strip()
    if not supabase_url or not supabase_anon_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Supabase authentication is not configured on the server.",
        )
    return supabase_url, supabase_anon_key


def _extract_bearer_token(request: Request) -> str | None:
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and token.strip():
        return token.strip()
    return None


@router.post("/signin")
async def sign_in(payload: AuthCredentials, request: Request) -> dict:
    supabase_url, anon_key = _supabase_auth_config(request)
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{supabase_url}/auth/v1/token?grant_type=password",
            headers={"apikey": anon_key, "Content-Type": "application/json"},
            json={"email": payload.email, "password": payload.password},
        )
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400:
        detail = data.get("msg") or data.get("error_description") or data.get("message") or "Invalid email or password."
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return data


@router.post("/signup")
async def sign_up(payload: AuthCredentials, request: Request) -> dict:
    supabase_url, anon_key = _supabase_auth_config(request)
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{supabase_url}/auth/v1/signup",
            headers={"apikey": anon_key, "Content-Type": "application/json"},
            json={"email": payload.email, "password": payload.password},
        )
    data = resp.json() if resp.content else {}
    if resp.status_code >= 400:
        detail = data.get("msg") or data.get("error_description") or data.get("message") or "Unable to create account."
        raise HTTPException(status_code=resp.status_code, detail=detail)
    return data


@router.post("/signout")
async def sign_out(request: Request) -> dict:
    supabase_url, anon_key = _supabase_auth_config(request)
    token = _extract_bearer_token(request)
    if token:
        async with httpx.AsyncClient(timeout=15.0) as client:
            await client.post(
                f"{supabase_url}/auth/v1/logout",
                headers={
                    "apikey": anon_key,
                    "Authorization": f"Bearer {token}",
                },
            )
    return {"signed_out": True}


@router.get("/session")
async def get_session(request: Request) -> dict:
    supabase_url, anon_key = _supabase_auth_config(request)
    token = _extract_bearer_token(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{supabase_url}/auth/v1/user",
            headers={
                "apikey": anon_key,
                "Authorization": f"Bearer {token}",
            },
        )
    if resp.status_code >= 400:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")
    return {"user": resp.json()}
