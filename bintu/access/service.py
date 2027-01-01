"""Bintu organization and collection authorization."""

from __future__ import annotations

from typing import Protocol

from bintu.access.models import AccessContext, AccessDecision
from bintu.identity.models import Principal

_READ_ACTIONS = frozenset(
    {"access", "read", "list", "answer", "retrieve", "knowledge.retrieve"}
)
_WRITE_ACTIONS = frozenset({"write", "ingest", "refresh", "delete", "update", "create"})
_ORG_ADMIN_ROLES = frozenset({"owner", "admin"})
_COLLECTION_WRITE_ROLES = frozenset({"admin", "member"})
API_KEY_WRITE_SCOPE = "knowledge:write"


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

    async def get_collection_role(
        self,
        *,
        user_id: str,
        collection_id: str,
    ) -> str | None: ...


def _denied(
    reason: str,
    organization_id: str | None,
    collection_id: str | None,
    role: str | None,
) -> AccessDecision:
    return AccessDecision(
        allowed=False,
        reason=reason,
        organization_id=organization_id,
        collection_id=collection_id,
        role=role,
        access_context=None,
    )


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
        if normalized_action not in _READ_ACTIONS | _WRITE_ACTIONS:
            raise ValueError(f"unknown action: {normalized_action}")

        org_id = _normalize_optional_id(organization_id)
        col_id = _normalize_optional_id(collection_id)

        bound_org = _normalize_optional_id(principal.organization_id)
        if bound_org is not None and org_id != bound_org:
            return _denied("api_key_organization_mismatch", org_id, col_id, None)

        if (
            normalized_action in _WRITE_ACTIONS
            and principal.identity_type == "api_key"
            and API_KEY_WRITE_SCOPE not in principal.scopes
        ):
            return _denied("api_key_write_scope_required", org_id, col_id, None)

        if org_id is None:
            role = "personal"
        else:
            role = await self._repository.get_organization_role(
                user_id=principal.user_id,
                organization_id=org_id,
            )
            if role is None:
                return _denied("organization_membership_required", org_id, col_id, None)

        collections = await self._repository.list_accessible_collections(
            user_id=principal.user_id,
            organization_id=org_id,
            organization_role=role if org_id is not None else None,
        )
        permitted = [
            item
            for item in collections
            if isinstance(item, dict)
            and isinstance(item.get("collection_id"), str)
            and item["collection_id"].strip()
        ]

        if col_id is not None and not any(
            item["collection_id"] == col_id for item in permitted
        ):
            return _denied("collection_access_denied", org_id, col_id, role)

        if normalized_action in _WRITE_ACTIONS:
            reason = await self._write_denial(
                principal, org_id, role, col_id, permitted
            )
            if reason is not None:
                return _denied(reason, org_id, col_id, role)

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

    async def _write_denial(
        self,
        principal: Principal,
        org_id: str | None,
        role: str,
        col_id: str | None,
        permitted: list[dict[str, object]],
    ) -> str | None:
        if org_id is None:
            if col_id is None:
                return None
            owner = next(
                (
                    item.get("owner_user_id")
                    for item in permitted
                    if item["collection_id"] == col_id
                ),
                None,
            )
            return None if owner == principal.user_id else "collection_write_role_required"

        if role in _ORG_ADMIN_ROLES:
            return None
        if role == "member" and col_id is not None:
            collection_role = await self._repository.get_collection_role(
                user_id=principal.user_id,
                collection_id=col_id,
            )
            if collection_role in _COLLECTION_WRITE_ROLES:
                return None
            return "collection_write_role_required"
        return "insufficient_organization_role"
