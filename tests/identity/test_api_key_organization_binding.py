"""Organization binding is carried from issuance to the principal."""

from __future__ import annotations

import asyncio
import hashlib

from bintu.identity.service import IdentityService
from bintu.security.api_keys import verify_bintu_api_key

ORG = "11111111-1111-1111-1111-111111111111"


class Repo:
    def __init__(self, row: dict | None = None) -> None:
        self.row = row
        self.inserted: dict | None = None

    async def insert_api_key(self, **kwargs) -> str:
        self.inserted = kwargs
        return "key-1"

    async def find_api_key(self, *, key_hash: str):
        return None if self.row is None else {**self.row, "key_hash": key_hash}


def _verify(row: dict):
    return asyncio.run(verify_bintu_api_key("secret", Repo(row)))


def test_verified_key_carries_organization() -> None:
    verified = _verify({"user_id": "u1", "scopes": [], "organization_id": ORG})
    assert verified is not None and verified.organization_id == ORG


def test_unbound_key_has_no_organization() -> None:
    for row in (
        {"user_id": "u1", "scopes": []},
        {"user_id": "u1", "scopes": [], "organization_id": None},
        {"user_id": "u1", "scopes": [], "organization_id": ""},
    ):
        verified = _verify(row)
        assert verified is not None and verified.organization_id is None


def test_principal_carries_binding() -> None:
    principal = IdentityService.principal_for_api_key("u1", (), organization_id=ORG)
    assert principal.organization_id == ORG
    assert IdentityService.principal_for_api_key("u1").organization_id is None


def test_create_api_key_forwards_binding_only_when_set() -> None:
    repo = Repo()
    service = IdentityService(repo)
    asyncio.run(service.create_api_key(user_id="u1", name="n", organization_id=ORG))
    assert repo.inserted["organization_id"] == ORG
    asyncio.run(service.create_api_key(user_id="u1", name="n"))
    assert "organization_id" not in repo.inserted
