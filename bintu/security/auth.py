"""Authentication and authorization for Bintu.

This module enforces API and MCP access control while keeping request validation independent from extraction logic.

Important boundaries, invariants, and compatibility notes are documented here so the module stays focused on its owned behavior without drifting into unrelated routing or storage concerns.
"""

import hashlib
import hmac
import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request as URLRequest
from urllib.request import urlopen

from fastapi import HTTPException
from fastapi.security import APIKeyHeader, HTTPBearer
from starlette.requests import Request

from bintu.settings import Settings

logger = logging.getLogger("bintu.auth")


# SecurityBase instances used ONLY as OpenAPI documentation markers via
# Security(...) in route dependencies: auto_error=False means they never
# reject, runtime auth stays in verify_api_access / verify_supabase_user.
# scheme_name controls the key FastAPI writes into components.securitySchemes,
# which is what Swagger UI's Authorize dialog binds to.
api_key_scheme = APIKeyHeader(
    name="X-API-Key",
    scheme_name="ApiKeyAuth",
    description="Service API key.",
    auto_error=False,
)
bearer_scheme = HTTPBearer(scheme_name="BearerAuth", description="Supabase session token.", auto_error=False)



def _bearer_challenge_header(request: Request, fallback_scheme: str = "Bearer") -> str:
    configured = (getattr(getattr(request.app.state, "settings", None), "oauth_resource_url", "") or "").strip().rstrip("/")
    base = configured or str(request.base_url).rstrip("/")
    metadata_url = f"{base}/.well-known/oauth-protected-resource"
    if fallback_scheme == "Bearer":
        return f'Bearer resource_metadata="{metadata_url}"'
    return f'Bearer realm="bintu", resource_metadata="{metadata_url}", {fallback_scheme}'

def _secret_matches(provided: str, expected: str) -> bool:
    return bool(expected) and hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def verify_api_access(request: Request, settings: Settings) -> None:
    if settings.require_auth and not settings.api_key:
        raise HTTPException(
            status_code=500,
            detail={
                "code": "auth_misconfiguration",
                "message": (
                    "Strict authentication is required but BINTU_API_KEY "
                    "is not configured on this service."
                ),
            },
        )
    if not settings.api_key:
        return

    api_key_valid = _secret_matches(
        request.headers.get("X-API-Key", ""),
        settings.api_key,
    )
    if not api_key_valid:
        logger.warning(
            "auth_rejected has_api_key_header=%s",
            "X-API-Key" in request.headers,
        )
        raise HTTPException(
            status_code=401,
            detail={
                "code": "invalid_api_key",
                "message": "A valid API key is required.",
            },
            headers={"WWW-Authenticate": "ApiKey"},
        )


def verify_docs_api_access(request: Request, settings: Settings) -> None:
    """Require an explicitly configured service key for public docs endpoints."""
    if not settings.api_key:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "auth_misconfiguration",
                "message": "BINTU_API_KEY is not configured on this service.",
            },
        )

    verify_api_access(request, settings)


def verify_mcp_api_access(request: Request, settings: Settings) -> None:
    """Authenticate MCP clients with the Bintu MCP key or Bintu API key."""
    if _secret_matches(
        request.headers.get("X-API-Key", ""),
        settings.bintu_mcp_api_key,
    ):
        return
    verify_api_access(request, settings)


def _bearer_matches(request: Request, settings: Settings) -> bool:
    """True when a Bintu bearer credential is valid for MCP access."""
    scheme, separator, token = request.headers.get("Authorization", "").partition(" ")
    if not separator or scheme.lower() != "bearer":
        return False
    candidate = token.strip()
    return _secret_matches(
        candidate,
        settings.bintu_mcp_api_key,
    ) or _secret_matches(candidate, settings.api_key)


def verify_mcp_execution_access(request: Request, settings: Settings) -> None:
    """Require a Bintu credential for MCP execution."""
    if _bearer_matches(request, settings):
        return
    verify_mcp_api_access(request, settings)


def verify_supabase_user(request: Request, settings: Settings) -> str:
    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")
    token = token.strip()
    invalid_token = (
        not token
        or len(token) > 8192
        or not token.isascii()
        or any(ord(character) < 33 or ord(character) > 126 for character in token)
    )
    if not separator or scheme.lower() != "bearer" or invalid_token:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "invalid_session",
                "message": "A valid sign-in session is required.",
            },
            headers={"WWW-Authenticate": _bearer_challenge_header(request, "Bearer")},
        )

    if not settings.supabase_url or not settings.supabase_anon_key:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_not_configured",
                "message": "Mobile sign-in is not configured on this service.",
            },
        )

    try:
        parsed_url = urlsplit(settings.supabase_url)
    except ValueError as error:
        logger.error("invalid_supabase_url_configuration")
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_not_configured",
                "message": "Mobile sign-in is unavailable.",
            },
        ) from error
    local_http = parsed_url.scheme == "http" and parsed_url.hostname in {
        "localhost",
        "127.0.0.1",
    }
    invalid_url = (
        not parsed_url.hostname
        or (parsed_url.scheme != "https" and not local_http)
        or parsed_url.path not in {"", "/"}
        or bool(parsed_url.query or parsed_url.fragment or parsed_url.username or parsed_url.password)
    )
    if invalid_url:
        logger.error("invalid_supabase_url_configuration")
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_not_configured",
                "message": "Mobile sign-in is unavailable.",
            },
        )
    if "\r" in settings.supabase_anon_key or "\n" in settings.supabase_anon_key:
        logger.error("invalid_supabase_anon_key_configuration")
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_not_configured",
                "message": "Mobile sign-in is unavailable.",
            },
        )

    try:
        auth_request = URLRequest(
            f"{settings.supabase_url}/auth/v1/user",
            headers={
                "apikey": settings.supabase_anon_key,
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
        )
        with urlopen(auth_request, timeout=5) as response:
            body = response.read(65537)
    except ValueError as error:
        logger.error("invalid_supabase_auth_configuration")
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_not_configured",
                "message": "Mobile sign-in is unavailable.",
            },
        ) from error
    except HTTPError as error:
        if error.code in {400, 401, 403}:
            raise HTTPException(
                status_code=401,
                detail={
                    "code": "invalid_session",
                    "message": "Your sign-in session is invalid or expired.",
                },
                headers={"WWW-Authenticate": _bearer_challenge_header(request, "Bearer")},
            ) from error
        logger.warning("supabase_auth_unavailable status=%d", error.code)
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_unavailable",
                "message": "Sign-in verification is temporarily unavailable.",
            },
        ) from error
    except (URLError, TimeoutError, OSError) as error:
        logger.warning("supabase_auth_unavailable error_type=%s", type(error).__name__)
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_unavailable",
                "message": "Sign-in verification is temporarily unavailable.",
            },
        ) from error

    if len(body) > 65536:
        logger.warning("supabase_auth_invalid_response reason=response_too_large")
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_unavailable",
                "message": "Sign-in verification returned an invalid response.",
            },
        )
    try:
        user = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.warning("supabase_auth_invalid_response reason=invalid_json")
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_unavailable",
                "message": "Sign-in verification returned an invalid response.",
            },
        ) from error

    user_id = user.get("id") if isinstance(user, dict) else None
    if not isinstance(user_id, str) or not user_id:
        logger.warning("supabase_auth_invalid_response reason=missing_user_id")
        raise HTTPException(
            status_code=503,
            detail={
                "code": "mobile_auth_unavailable",
                "message": "Sign-in verification returned an invalid response.",
            },
        )
    if not user.get("email_confirmed_at"):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "email_not_verified",
                "message": "Verify your email address before using the app.",
            },
        )
    return user_id


def rate_limit_identity(request: Request, settings: Settings) -> str:
    credential = _presented_credential(request)
    if credential:
        fingerprint = hashlib.sha256(credential.encode("utf-8")).hexdigest()[:16]
        return f"credential:{fingerprint}"

    return request.client.host if request.client else "unknown"


def _presented_credential(request: Request) -> str | None:
    """Whatever credential the caller sent, raw — never logged or stored."""
    header_key = request.headers.get("X-API-Key", "").strip()
    if header_key:
        return header_key
    scheme, separator, token = request.headers.get("Authorization", "").partition(" ")
    if separator and scheme.lower() == "bearer" and token.strip():
        return token.strip()
    return None


def mcp_rate_limit_identity(request: Request, settings: Settings) -> str:
    """Use a validated Bintu credential fingerprint, or the client IP.

    Bearer credentials take precedence, matching MCP execution authorization.
    Invalid headers must not create new buckets or override a valid credential.
    Raw credentials never appear in the returned identity.
    """
    scheme, separator, token = request.headers.get("Authorization", "").partition(" ")
    bearer = token.strip() if separator and scheme.lower() == "bearer" else ""
    header_key = request.headers.get("X-API-Key", "")

    for credential in (bearer, header_key):
        if credential and (
            _secret_matches(credential, settings.bintu_mcp_api_key)
            or _secret_matches(credential, settings.api_key)
        ):
            fingerprint = hashlib.sha256(credential.encode("utf-8")).hexdigest()[:16]
            return f"mcp:{fingerprint}"

    return request.client.host if request.client else "unknown"
