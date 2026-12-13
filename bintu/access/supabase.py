"""Supabase lookups used by Bintu access decisions."""

from __future__ import annotations

import inspect
from typing import Any


async def _exec(query: Any) -> Any:
    result = query.execute()
    if inspect.isawaitable(result):
        return await result
    return result


def _extract_collection_ids(rows: list[Any]) -> list[str]:
    return sorted(
        {
            row["collection_id"].strip()
            for row in rows
            if isinstance(row, dict)
            and isinstance(row.get("collection_id"), str)
            and row["collection_id"].strip()
        }
    )


def _normalize_collections(rows: list[Any]) -> list[dict[str, object]]:
    seen_ids: set[str] = set()
    normalized: list[dict[str, object]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        raw_id = row.get("id")
        if not isinstance(raw_id, str):
            continue
        collection_id = raw_id.strip()
        if not collection_id or collection_id in seen_ids:
            continue
        seen_ids.add(collection_id)
        raw_labels = row.get("access_labels")
        labels = (
            sorted(
                {
                    item.strip()
                    for item in raw_labels
                    if isinstance(item, str) and item.strip()
                }
            )
            if isinstance(raw_labels, list)
            else []
        )
        normalized.append(
            {
                "collection_id": collection_id,
                "access_labels": labels,
                "owner_user_id": (
                    row["owner_user_id"]
                    if isinstance(row.get("owner_user_id"), str)
                    else None
                ),
            }
        )
    return normalized


class SupabaseAccessRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    async def get_organization_role(
        self,
        *,
        user_id: str,
        organization_id: str,
    ) -> str | None:
        response = await _exec(
            self._client.table("organization_members")
            .select("role")
            .eq("user_id", user_id)
            .eq("organization_id", organization_id)
            .maybe_single()
        )
        if response is None:
            return None
        row = getattr(response, "data", None)
        role = row.get("role") if isinstance(row, dict) else None
        if not isinstance(role, str):
            return None
        cleaned = role.strip()
        return cleaned or None

    async def list_accessible_collections(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        organization_role: str | None,
    ) -> list[dict[str, object]]:
        if organization_id is None:
            owned_response = await _exec(
                self._client.table("collections")
                .select("id,access_labels,owner_user_id,organization_id")
                .eq("owner_user_id", user_id)
                .is_("organization_id", "null")
            )
            member_response = await _exec(
                self._client.table("collection_members")
                .select("collection_id")
                .eq("user_id", user_id)
            )
            member_collection_ids = _extract_collection_ids(
                getattr(member_response, "data", None) or []
            )
            shared_rows: list[Any] = []
            if member_collection_ids:
                shared_response = await _exec(
                    self._client.table("collections")
                    .select("id,access_labels,owner_user_id,organization_id")
                    .in_("id", member_collection_ids)
                    .is_("organization_id", "null")
                )
                shared_rows = getattr(shared_response, "data", None) or []
            return _normalize_collections(
                (getattr(owned_response, "data", None) or []) + shared_rows
            )

        if organization_role in {"owner", "admin"}:
            response = await _exec(
                self._client.table("collections")
                .select("id,access_labels,owner_user_id,organization_id")
                .eq("organization_id", organization_id)
            )
            return _normalize_collections(getattr(response, "data", None) or [])

        membership_response = await _exec(
            self._client.table("collection_members")
            .select("collection_id")
            .eq("user_id", user_id)
        )
        member_collection_ids = _extract_collection_ids(
            getattr(membership_response, "data", None) or []
        )
        if not member_collection_ids:
            return []

        response = await _exec(
            self._client.table("collections")
            .select("id,access_labels,owner_user_id,organization_id")
            .in_("id", member_collection_ids)
            .eq("organization_id", organization_id)
        )
        return _normalize_collections(getattr(response, "data", None) or [])

    async def get_collection_role(
        self,
        *,
        user_id: str,
        collection_id: str,
    ) -> str | None:
        response = await _exec(
            self._client.table("collection_members")
            .select("role")
            .eq("user_id", user_id)
            .eq("collection_id", collection_id)
            .maybe_single()
        )
        if response is None:
            return None
        row = getattr(response, "data", None)
        role = row.get("role") if isinstance(row, dict) else None
        if not isinstance(role, str):
            return None
        return role.strip() or None
