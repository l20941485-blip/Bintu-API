"""Supabase persistence for Bintu API keys."""

from __future__ import annotations

import inspect
from datetime import UTC, datetime
from typing import Any


async def _exec(query: Any) -> Any:
    result = query.execute()
    if inspect.isawaitable(result):
        return await result
    return result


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
        organization_id: str | None = None,
    ) -> str:
        row: dict[str, Any] = {
            "user_id": user_id,
            "key_hash": key_hash,
            "name": name,
            "scopes": list(scopes),
        }
        if organization_id:
            row["organization_id"] = organization_id
        response = await _exec(self._client.table("api_keys").insert(row))
        rows = response.data or []
        api_key_id = rows[0].get("id") if rows else None
        if not isinstance(api_key_id, str) or not api_key_id.strip():
            raise ValueError("Supabase did not return the created API key ID")
        return api_key_id

    async def revoke_api_key(
        self,
        *,
        user_id: str,
        api_key_id: str,
        organization_id: str | None = None,
    ) -> bool:
        query = self._client.table("api_keys").update(
            {"revoked_at": datetime.now(UTC).isoformat()}
        )
        if organization_id:
            query = query.eq("organization_id", organization_id)
        else:
            query = query.eq("user_id", user_id)
        response = await _exec(query.eq("id", api_key_id).is_("revoked_at", "null"))
        return bool(response.data)

    async def list_api_keys(
        self,
        *,
        user_id: str,
        organization_id: str | None = None,
    ) -> list[dict[str, object]]:
        query = self._client.table("api_keys").select(
            "id,name,scopes,organization_id,created_at,last_used_at,revoked_at"
        )
        if organization_id:
            query = query.eq("organization_id", organization_id)
        else:
            query = query.eq("user_id", user_id)
        response = await _exec(query.order("created_at", desc=True))
        return [row for row in (response.data or []) if isinstance(row, dict)]

    async def find_api_key(self, *, key_hash: str) -> dict[str, object] | None:
        response = await _exec(
            self._client.table("api_keys")
            .select("id,user_id,scopes,key_hash,organization_id")
            .eq("key_hash", key_hash)
            .is_("revoked_at", "null")
            .maybe_single()
        )

        if response is None:
            return None

        key = response.data
        if isinstance(key, dict):
            await _exec(
                self._client.table("api_keys")
                .update({"last_used_at": datetime.now(UTC).isoformat()})
                .eq("id", key["id"])
            )
            return key

        return None
