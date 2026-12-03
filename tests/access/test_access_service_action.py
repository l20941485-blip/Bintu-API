"""Tests for action-aware access authorization."""

from __future__ import annotations

import pytest

from bintu.access.service import AccessService
from bintu.identity.models import Principal


class StubAccessRepository:
    async def list_accessible_collections(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        organization_role: str | None,
    ) -> list[dict[str, object]]:
        return [
            {
                "collection_id": "44444444-4444-4444-4444-444444444444",
                "access_labels": ["docs"],
            }
        ]

    async def get_organization_role(
        self,
        *,
        user_id: str,
        organization_id: str,
    ) -> str | None:
        return "owner"


@pytest.mark.asyncio
async def test_authorize_accepts_explicit_action() -> None:
    service = AccessService(StubAccessRepository())
    principal = Principal(
        user_id="11111111-1111-1111-1111-111111111111",
        identity_type="user",
    )

    decision = await service.authorize(
        principal,
        action="knowledge.retrieve",
        organization_id="33333333-3333-3333-3333-333333333333",
        collection_id="44444444-4444-4444-4444-444444444444",
    )

    assert decision.allowed is True
    assert decision.access_context is not None
    assert decision.access_context.user_id == principal.user_id
    assert decision.access_context.permitted_access_labels == ("docs",)


@pytest.mark.asyncio
async def test_authorize_preserves_default_action() -> None:
    service = AccessService(StubAccessRepository())
    principal = Principal(
        user_id="11111111-1111-1111-1111-111111111111",
        identity_type="user",
    )

    decision = await service.authorize(
        principal,
        organization_id="33333333-3333-3333-3333-333333333333",
        collection_id="44444444-4444-4444-4444-444444444444",
    )

    assert decision.allowed is True


@pytest.mark.asyncio
async def test_authorize_rejects_blank_action() -> None:
    service = AccessService(StubAccessRepository())
    principal = Principal(
        user_id="11111111-1111-1111-1111-111111111111",
        identity_type="user",
    )

    with pytest.raises(ValueError, match="action must not be blank"):
        await service.authorize(principal, action="   ")
