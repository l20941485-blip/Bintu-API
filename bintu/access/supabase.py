"""Supabase lookups used by Bintu access decisions."""

from __future__ import annotations

from typing import Any


class SupabaseAccessRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def get_organization_role(
        self,
        *,
        user_id: str,
        organization_id: str,
    ) -> str | None:
        response = await (
            self._client.table("organization_members")
            .select("role")
            .eq("user_id", user_id)
            .eq("organization_id", organization_id)
            .maybe_single()
            .execute()
        )
        row = response.data
        role = row.get("role") if isinstance(row, dict) else None
        return role if isinstance(role, str) else None

    async def list_accessible_collections(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        organization_role: str | None,
    ) -> list[dict[str, object]]:
        if organization_id is None:
            owned_response = await (
                self._client.table("collections")
                .select("id,access_labels,owner_user_id,organization_id")
                .eq("owner_user_id", user_id)
                .is_("organization_id", "null")
                .execute()
            )
            member_response = await (
                self._client.table("collection_members")
                .select("collection_id")
                .eq("user_id", user_id)
                .execute()
            )
            collection_ids = {
                row["collection_id"]
                for row in member_response.data or []
                if isinstance(row, dict) and isinstance(row.get("collection_id"), str)
            }
            if not collection_ids:
                return [
                    row for row in owned_response.data or [] if isinstance(row, dict)
                ]
            shared_response = await (
                self._client.table("collections")
                .select("id,access_labels,owner_user_id,organization_id")
                .in_("id", list(collection_ids))
                .is_("organization_id", "null")
                .execute()
            )
            rows = (owned_response.data or []) + (shared_response.data or [])
        elif organization_role in {"owner", "admin"}:
            response = await (
                self._client.table("collections")
                .select("id,access_labels,owner_user_id,organization_id")
                .eq("organization_id", organization_id)
                .execute()
            )
            rows = response.data or []
        else:
            membership_response = await (
                self._client.table("collection_members")
                .select("collection_id")
                .eq("user_id", user_id)
                .execute()
            )
            collection_ids = [
                row["collection_id"]
                for row in membership_response.data or []
                if isinstance(row, dict) and isinstance(row.get("collection_id"), str)
            ]
            if not collection_ids:
                return []
            response = await (
                self._client.table("collections")
                .select("id,access_labels,owner_user_id,organization_id")
                .eq("organization_id", organization_id)
                .in_("id", collection_ids)
                .execute()
            )
            rows = response.data or []

        return [
            {
                "collection_id": row["id"],
                "access_labels": row.get("access_labels") or [],
            }
            for row in rows
            if isinstance(row, dict) and isinstance(row.get("id"), str)
        ]
