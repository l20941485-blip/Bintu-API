"""The acting API key's ID reaches the audit detail."""

from __future__ import annotations

import asyncio

from bintu.access.models import AccessDecision
from bintu.audit.models import AuditEvent
from bintu.audit.service import AuditService
from bintu.identity.service import IdentityService
from bintu.security.api_keys import verify_bintu_api_key

KEY_ID = "cccccccc-0000-0000-0000-000000000003"


class LookupRepo:
    def __init__(self, row: dict) -> None:
        self.row = row

    async def find_api_key(self, *, key_hash: str):
        return {**self.row, "key_hash": key_hash}


class MemoryRepo:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def persist(self, event: AuditEvent) -> None:
        self.events.append(event)


def test_verified_key_carries_its_id() -> None:
    verified = asyncio.run(
        verify_bintu_api_key("s", LookupRepo({"id": KEY_ID, "user_id": "u1", "scopes": []}))
    )
    assert verified is not None and verified.api_key_id == KEY_ID


def test_missing_id_becomes_none() -> None:
    verified = asyncio.run(
        verify_bintu_api_key("s", LookupRepo({"user_id": "u1", "scopes": []}))
    )
    assert verified is not None and verified.api_key_id is None


def test_audit_detail_names_the_key() -> None:
    principal = IdentityService.principal_for_api_key("u1", (), api_key_id=KEY_ID)
    decision = AccessDecision(
        allowed=True, reason="allowed", organization_id=None,
        collection_id=None, role="personal", access_context=None,
    )
    repo = MemoryRepo()
    asyncio.run(AuditService(repo).record_decision(principal, decision, action="read"))
    assert repo.events[0].detail["api_key_id"] == KEY_ID
