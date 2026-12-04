"""Supabase persistence for Bintu API keys."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any


class SupabaseAPIKeyRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def insert_api_key(
        self,
        *,
        user_id: str,
        key_hash: str,
        name: str,
        scopes: tuple[str, ...],
    ) -> str:
        response = await asyncio.to_thread(
            lambda: (
                self._client.table("api_keys")
                .insert(
                    {
                        "user_id": user_id,
                        "key_hash": key_hash,
                        "name": name,
                        "scopes": list(scopes),
                    }
                )
                .execute()
            )
        )
        rows = response.data or []
        api_key_id = rows[0].get("id") if rows else None
        if not isinstance(api_key_id, str) or not api_key_id.strip():
            raise ValueError("Supabase did not return the created API key ID")
        return api_key_id

    async def revoke_api_key(self, *, user_id: str, api_key_id: str) -> bool:
        response = await asyncio.to_thread(
            lambda: (
                self._client.table("api_keys")
                .update({"revoked_at": datetime.now(UTC).isoformat()})
                .eq("user_id", user_id)
                .eq("id", api_key_id)
                .is_("revoked_at", "null")
                .execute()
            )
        )
        return bool(response.data)

    async def find_api_key(self, *, key_hash: str) -> dict[str, object] | None:
        response = await asyncio.to_thread(
            lambda: (
                self._client.table("api_keys")
                .select("id,user_id,scopes,key_hash")
                .eq("key_hash", key_hash)
                .is_("revoked_at", "null")
                .maybe_single()
                .execute()
            )
        )
        if response is None:
            return None

        key = response.data
        if isinstance(key, dict):
            await asyncio.to_thread(
                lambda: (
                    self._client.table("api_keys")
                    .update({"last_used_at": datetime.now(UTC).isoformat()})
                    .eq("id", key["id"])
                    .execute()
                )
            )
        return key
