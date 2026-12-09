"""Bintu organization and collection authorization."""

from __future__ import annotations

from typing import Protocol

from bintu.access.models import AccessContext, AccessDecision
from bintu.identity.models import Principal

_WRITE_ACTIONS = frozenset({"write", "ingest", "refresh", "delete", "update", "create"})


def _normalize_optional_id(value: str | None) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


class AccessRepository(Protocol):
    async def list_accessible_collections(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        organization_role: str | None,
    ) -> list[dict[str, object]]: ...

    async def get_organization_role(
        self,
        *,
        user_id: str,
        organization_id: str,
    ) -> str | None: ...


class AccessService:
    def __init__(self, repository: AccessRepository) -> None:
        self._repository = repository

    async def authorize(
        self,
        principal: Principal,
        *,
        action: str = "access",
        organization_id: str | None = None,
        collection_id: str | None = None,
    ) -> AccessDecision:
        normalized_action = action.strip().lower() if isinstance(action, str) else ""
        if not normalized_action:
            raise ValueError("action must not be blank")

        org_id = _normalize_optional_id(organization_id)
        col_id = _normalize_optional_id(collection_id)

        if org_id is None:
            role = "personal"
        else:
            role = await self._repository.get_organization_role(
                user_id=principal.user_id,
                organization_id=org_id,
            )
            if role is None:
                return AccessDecision(
                    allowed=False,
                    reason="organization_membership_required",
                    organization_id=org_id,
                    collection_id=col_id,
                    role=None,
                    access_context=None,
                )

        if (
            org_id is not None
            and normalized_action in _WRITE_ACTIONS
            and role not in {"owner", "admin", "editor", "member"}
        ):
            return AccessDecision(
                allowed=False,
                reason="insufficient_organization_role",
                organization_id=org_id,
                collection_id=col_id,
                role=role,
                access_context=None,
            )

        collections = await self._repository.list_accessible_collections(
            user_id=principal.user_id,
            organization_id=org_id,
            organization_role=role if org_id is not None else None,
        )
        permitted = [
            item
            for item in collections
            if isinstance(item.get("collection_id"), str) and item["collection_id"].strip()
        ]

        if col_id is not None and not any(
            item["collection_id"] == col_id for item in permitted
        ):
            return AccessDecision(
                allowed=False,
                reason="collection_access_denied",
                organization_id=org_id,
                collection_id=col_id,
                role=role,
                access_context=None,
            )

        selected = [
            item
            for item in permitted
            if col_id is None or item["collection_id"] == col_id
        ]
        labels = sorted(
            {
                label.strip()
                for item in selected
                for label in item.get("access_labels", [])
                if isinstance(label, str) and label.strip()
            }
        )
        context = AccessContext(
            user_id=principal.user_id,
            organization_id=org_id,
            role=role,
            permitted_collection_ids=tuple(
                str(item["collection_id"]) for item in selected
            ),
            permitted_access_labels=tuple(labels),
        )
        return AccessDecision(
            allowed=True,
            reason="authorized",
            organization_id=org_id,
            collection_id=col_id,
            role=role,
            access_context=context,
        )
