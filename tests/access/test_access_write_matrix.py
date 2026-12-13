"""Role matrix for write actions."""

from __future__ import annotations

import pytest

from bintu.access.service import AccessService
from bintu.identity.models import Principal

ORG = "33333333-3333-3333-3333-333333333333"
COL = "44444444-4444-4444-4444-444444444444"
USER = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"


class Repo:
    def __init__(self, org_role=None, col_role=None, owner=OTHER):
        self.org_role = org_role
        self.col_role = col_role
        self.owner = owner

    async def list_accessible_collections(self, **_):
        return [
            {"collection_id": COL, "access_labels": [], "owner_user_id": self.owner}
        ]

    async def get_organization_role(self, **_):
        return self.org_role

    async def get_collection_role(self, **_):
        return self.col_role


def _principal() -> Principal:
    return Principal(user_id=USER, identity_type="user")


async def _write(repo, action="ingest", org=ORG, col=COL):
    return await AccessService(repo).authorize(
        _principal(), action=action, organization_id=org, collection_id=col
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["ingest", "refresh", "delete"])
@pytest.mark.parametrize("role", ["owner", "admin"])
async def test_org_admins_write_anywhere(action, role) -> None:
    assert (await _write(Repo(role), action)).allowed
    assert (await _write(Repo(role), action, col=None)).allowed


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("col_role", "allowed"),
    [("admin", True), ("member", True), ("viewer", False), (None, False)],
)
async def test_member_needs_collection_write_role(col_role, allowed) -> None:
    decision = await _write(Repo("member", col_role))
    assert decision.allowed is allowed


@pytest.mark.asyncio
async def test_member_cannot_write_collectionless_documents() -> None:
    decision = await _write(Repo("member", "admin"), col=None)
    assert decision.allowed is False
    assert decision.reason == "insufficient_organization_role"


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["ingest", "refresh", "delete"])
async def test_viewer_cannot_write(action) -> None:
    decision = await _write(Repo("viewer", "viewer"), action)
    assert decision.allowed is False
    assert decision.reason == "insufficient_organization_role"


@pytest.mark.asyncio
async def test_viewer_can_read() -> None:
    assert (await _write(Repo("viewer", "viewer"), "read")).allowed


@pytest.mark.asyncio
async def test_personal_write_requires_collection_ownership() -> None:
    owned = await _write(Repo(owner=USER), org=None)
    shared = await _write(Repo(owner=OTHER), org=None)
    no_collection = await _write(Repo(), org=None, col=None)
    assert owned.allowed and no_collection.allowed
    assert shared.allowed is False


@pytest.mark.asyncio
async def test_unknown_action_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown action"):
        await _write(Repo("owner"), "ingset")


def _key(scopes: tuple[str, ...]) -> Principal:
    return Principal(user_id=USER, identity_type="api_key", scopes=scopes)


async def _as(principal: Principal, action: str):
    return await AccessService(Repo("owner")).authorize(
        principal, action=action, organization_id=ORG, collection_id=COL
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["ingest", "refresh", "delete"])
@pytest.mark.parametrize("scopes", [(), ("knowledge:read",)])
async def test_api_key_without_write_scope_cannot_write(action, scopes) -> None:
    decision = await _as(_key(scopes), action)
    assert decision.allowed is False
    assert decision.reason == "api_key_write_scope_required"


@pytest.mark.asyncio
async def test_api_key_with_write_scope_can_write() -> None:
    assert (await _as(_key(("knowledge:write",)), "ingest")).allowed


@pytest.mark.asyncio
async def test_scopeless_api_key_can_read() -> None:
    assert (await _as(_key(()), "read")).allowed


@pytest.mark.asyncio
async def test_write_scope_does_not_exceed_owner_role() -> None:
    decision = await AccessService(Repo("viewer", "viewer")).authorize(
        _key(("knowledge:write",)),
        action="ingest",
        organization_id=ORG,
        collection_id=COL,
    )
    assert decision.allowed is False
    assert decision.reason == "insufficient_organization_role"
