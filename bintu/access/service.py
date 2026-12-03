"""Bintu organization and collection authorization."""

from __future__ import annotations

from typing import Protocol

from bintu.access.models import AccessContext, AccessDecision
from bintu.identity.models import Principal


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
        if not action.strip():
            raise ValueError("action must not be blank")
        if organization_id is None:
            role = "personal"
        else:
            role = await self._repository.get_organization_role(
                user_id=principal.user_id,
                organization_id=organization_id,
            )
            if role is None:
                return AccessDecision(
                    allowed=False,
                    reason="organization_membership_required",
                    organization_id=organization_id,
                    collection_id=collection_id,
                    role=None,
                    access_context=None,
                )

        collections = await self._repository.list_accessible_collections(
            user_id=principal.user_id,
            organization_id=organization_id,
            organization_role=role if organization_id is not None else None,
        )
        permitted = [
            item
            for item in collections
            if isinstance(item.get("collection_id"), str)
        ]
        if collection_id is not None and not any(
            item["collection_id"] == collection_id for item in permitted
        ):
            return AccessDecision(
                allowed=False,
                reason="collection_access_denied",
                organization_id=organization_id,
                collection_id=collection_id,
                role=role,
                access_context=None,
            )

        selected = [
            item
            for item in permitted
            if collection_id is None or item["collection_id"] == collection_id
        ]
        labels = sorted(
            {
                label
                for item in selected
                for label in item.get("access_labels", [])
                if isinstance(label, str)
            }
        )
        context = AccessContext(
            user_id=principal.user_id,
            organization_id=organization_id,
            role=role,
            permitted_collection_ids=tuple(
                str(item["collection_id"]) for item in selected
            ),
            permitted_access_labels=tuple(labels),
        )
        return AccessDecision(
            allowed=True,
            reason="authorized",
            organization_id=organization_id,
            collection_id=collection_id,
            role=role,
            access_context=context,
        )
