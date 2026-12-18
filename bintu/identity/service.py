"""Identity services for constructing principals and managing API keys."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from typing import Protocol

from bintu.identity.models import Principal


class APIKeyRepository(Protocol):
    async def insert_api_key(
        self,
        *,
        user_id: str,
        key_hash: str,
        name: str,
        scopes: tuple[str, ...],
        organization_id: str | None = None,
    ) -> str: ...

    async def revoke_api_key(
        self,
        *,
        user_id: str,
        api_key_id: str,
        organization_id: str | None = None,
    ) -> bool: ...

    async def list_api_keys(
        self,
        *,
        user_id: str,
        organization_id: str | None = None,
    ) -> list[dict[str, object]]: ...



@dataclass(frozen=True)
class IssuedAPIKey:
    api_key_id: str
    secret: str


class IdentityService:
    def __init__(self, repository: APIKeyRepository) -> None:
        self._repository = repository

    @staticmethod
    def principal_for_user(
        user_id: str,
        *,
        scopes: tuple[str, ...] = (),
    ) -> Principal:
        if not user_id.strip():
            raise ValueError("user_id must not be blank")
        return Principal(user_id=user_id, identity_type="user", scopes=scopes)

    @staticmethod
    def principal_for_api_key(
        user_id: str,
        scopes: tuple[str, ...] = (),
        organization_id: str | None = None,
        api_key_id: str | None = None,
    ) -> Principal:
        if not user_id.strip():
            raise ValueError("user_id must not be blank")
        return Principal(
            user_id=user_id,
            identity_type="api_key",
            organization_id=organization_id,
            api_key_id=api_key_id,
            scopes=scopes,
        )

    async def create_api_key(
        self,
        *,
        user_id: str,
        name: str,
        scopes: tuple[str, ...] = (),
        organization_id: str | None = None,
    ) -> IssuedAPIKey:
        secret = f"bintu_{secrets.token_urlsafe(32)}"
        binding = {"organization_id": organization_id} if organization_id else {}
        api_key_id = await self._repository.insert_api_key(
            user_id=user_id,
            key_hash=hashlib.sha256(secret.encode("utf-8")).hexdigest(),
            name=name,
            scopes=scopes,
            **binding,
        )
        return IssuedAPIKey(api_key_id=api_key_id, secret=secret)

    async def list_api_keys(
        self,
        *,
        user_id: str,
        organization_id: str | None = None,
    ) -> list[dict[str, object]]:
        scope = {"organization_id": organization_id} if organization_id else {}
        return await self._repository.list_api_keys(user_id=user_id, **scope)

    async def revoke_api_key(
        self,
        *,
        user_id: str,
        api_key_id: str,
        organization_id: str | None = None,
    ) -> bool:
        scope = {"organization_id": organization_id} if organization_id else {}
        return await self._repository.revoke_api_key(
            user_id=user_id,
            api_key_id=api_key_id,
            **scope,
        )
