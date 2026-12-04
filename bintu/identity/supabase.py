"""Supabase persistence for Bintu API keys."""

from __future__ import annotations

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
        response = await (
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
        rows = response.data or []
        if not rows or not isinstance(rows[0].get("id"), str):
            raise ValueError("Supabase did not return the created API key ID")
        return rows[0]["id"]

    async def list_api_keys(self, *, user_id: str) -> list[dict[str, object]]:
        response = await (
            self._client.table("api_keys")
            .select("id,name,scopes,created_at,revoked_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
        return list(response.data or [])

    async def revoke_api_key(self, *, user_id: str, api_key_id: str) -> bool:
        response = await (
            self._client.table("api_keys")
            .update({"revoked_at": datetime.now(UTC).isoformat()})
            .eq("user_id", user_id)
            .eq("id", api_key_id)
            .is_("revoked_at", "null")
            .execute()
        )
        return bool(response.data)

    async def find_api_key(self, *, key_hash: str) -> dict[str, object] | None:
        response = await (
            self._client.table("api_keys")
            .select("id,user_id,scopes,key_hash")
            .eq("key_hash", key_hash)
            .is_("revoked_at", "null")
            .maybe_single()
            .execute()
        )
        if response is None:
            return None

        key = response.data
        if isinstance(key, dict):
            await (
                self._client.table("api_keys")
                .update({"last_used_at": datetime.now(UTC).isoformat()})
                .eq("id", key["id"])
                .execute()
            )
        return key
