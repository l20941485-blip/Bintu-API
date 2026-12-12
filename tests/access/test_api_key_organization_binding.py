"""Organization-bound API keys cannot act outside their organization."""

from __future__ import annotations

import asyncio

import pytest

from bintu.access.service import AccessService
from bintu.identity.models import Principal

ORG_A = "aaaaaaaa-0000-0000-0000-000000000001"
ORG_B = "bbbbbbbb-0000-0000-0000-000000000002"


class Repo:
    async def get_organization_role(self, *, user_id, organization_id):
        return "owner"

    async def get_collection_role(self, *, user_id, collection_id):
        return "admin"

    async def list_accessible_collections(
        self, *, user_id, organization_id, organization_role
    ):
        return [{"collection_id": "c1", "access_labels": []}]


def _authorize(principal: Principal, **kwargs):
    return asyncio.run(AccessService(Repo()).authorize(principal, **kwargs))


def _key(organization_id: str | None, scopes=("knowledge:write",)) -> Principal:
    return Principal(
        user_id="u1",
        identity_type="api_key",
        scopes=scopes,
        organization_id=organization_id,
    )


@pytest.mark.parametrize("action", ["read", "answer", "write", "ingest"])
def test_bound_key_allowed_in_its_organization(action: str) -> None:
    assert _authorize(_key(ORG_A), action=action, organization_id=ORG_A).allowed


@pytest.mark.parametrize("action", ["read", "answer", "write", "delete"])
def test_bound_key_denied_in_other_organization(action: str) -> None:
    decision = _authorize(_key(ORG_A), action=action, organization_id=ORG_B)
    assert not decision.allowed
    assert decision.reason == "api_key_organization_mismatch"


@pytest.mark.parametrize("action", ["read", "write"])
def test_bound_key_denied_without_organization(action: str) -> None:
    decision = _authorize(_key(ORG_A), action=action)
    assert not decision.allowed
    assert decision.reason == "api_key_organization_mismatch"


def test_bound_key_still_needs_write_scope() -> None:
    decision = _authorize(
        _key(ORG_A, scopes=()), action="write", organization_id=ORG_A
    )
    assert not decision.allowed
    assert decision.reason == "api_key_write_scope_required"


def test_unbound_key_unaffected_by_binding_rule() -> None:
    assert _authorize(_key(None), action="read", organization_id=ORG_B).allowed
    assert _authorize(_key(None), action="read").allowed
