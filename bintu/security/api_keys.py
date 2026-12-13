"""Verification of Bintu API key credentials."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from typing import Protocol


class APIKeyLookup(Protocol):
    async def find_api_key(self, *, key_hash: str) -> dict[str, object] | None: ...


@dataclass(frozen=True)
class VerifiedAPIKey:
    user_id: str
    scopes: tuple[str, ...]
    organization_id: str | None = None
    api_key_id: str | None = None


async def verify_bintu_api_key(
    secret: str,
    repository: APIKeyLookup,
) -> VerifiedAPIKey | None:
    if not secret:
        return None
    key_hash = hashlib.sha256(secret.encode("utf-8")).hexdigest()
    row = await repository.find_api_key(key_hash=key_hash)
    if not isinstance(row, dict):
        return None
    stored_hash = row.get("key_hash")
    user_id = row.get("user_id")
    scopes = row.get("scopes")
    if not isinstance(stored_hash, str) or not hmac.compare_digest(
        stored_hash,
        key_hash,
    ):
        return None
    if not isinstance(user_id, str) or not user_id:
        return None
    if not isinstance(scopes, list) or not all(
        isinstance(scope, str) for scope in scopes
    ):
        scopes = []
    organization_id = row.get("organization_id")
    if not isinstance(organization_id, str) or not organization_id:
        organization_id = None
    api_key_id = row.get("id")
    if not isinstance(api_key_id, str) or not api_key_id:
        api_key_id = None
    return VerifiedAPIKey(
        user_id=user_id,
        scopes=tuple(scopes),
        organization_id=organization_id,
        api_key_id=api_key_id,
    )


def bintu_api_key_from_headers(headers) -> str:
    """Return a Bintu database key from X-API-Key or a bintu_ Bearer token."""
    secret = headers.get("X-API-Key", "").strip()
    if secret:
        return secret
    scheme, separator, token = headers.get("Authorization", "").partition(" ")
    token = token.strip()
    if separator and scheme.lower() == "bearer" and token.startswith("bintu_"):
        return token
    return ""
