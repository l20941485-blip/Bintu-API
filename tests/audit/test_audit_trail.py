"""Audit trail records access decisions and never breaks requests."""

from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace

import pytest

from bintu.access.models import AccessDecision
from bintu.api import dependencies as deps
from bintu.audit.models import AuditEvent
from bintu.audit.service import AuditService
from bintu.audit.supabase import SupabaseAuditRepository
from bintu.identity.models import Principal
from bintu.storage import StorageFactory

ORG = "aaaaaaaa-0000-0000-0000-000000000001"


class MemoryRepo:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def persist(self, event: AuditEvent) -> None:
        self.events.append(event)


class FailingRepo:
    async def persist(self, event: AuditEvent) -> None:
        raise RuntimeError("database down")


def _decision(allowed: bool, reason: str, role: str | None = None) -> AccessDecision:
    return AccessDecision(
        allowed=allowed,
        reason=reason,
        organization_id=ORG,
        collection_id=None,
        role=role,
        access_context=None,
    )


def test_event_validates_required_fields() -> None:
    with pytest.raises(ValueError):
        AuditEvent.now(
            actor_user_id=" ", actor_type="user", action="read",
            outcome="allowed", reason="ok",
        )
    with pytest.raises(ValueError):
        AuditEvent.now(
            actor_user_id="u1", actor_type="user", action="read",
            outcome="maybe", reason="ok",
        )


def test_records_denied_decision_with_reason() -> None:
    repo = MemoryRepo()
    principal = Principal(user_id="u1", identity_type="user")
    asyncio.run(
        AuditService(repo).record_decision(
            principal, _decision(False, "organization_membership_required"),
            action="Write",
        )
    )
    event = repo.events[0]
    assert (event.outcome, event.action, event.organization_id) == ("denied", "write", ORG)
    assert event.reason == "organization_membership_required"


def test_api_key_detail_has_scopes_and_binding_only() -> None:
    repo = MemoryRepo()
    principal = Principal(
        user_id="u1", identity_type="api_key",
        scopes=("knowledge:write",), organization_id=ORG,
    )
    asyncio.run(
        AuditService(repo).record_decision(
            principal, _decision(True, "allowed", "owner"), action="read"
        )
    )
    assert dict(repo.events[0].detail) == {
        "role": "owner",
        "scopes": ["knowledge:write"],
        "bound_organization_id": ORG,
    }


def test_repository_failure_never_raises(caplog: pytest.LogCaptureFixture) -> None:
    principal = Principal(user_id="u1", identity_type="user")
    with caplog.at_level(logging.ERROR):
        asyncio.run(
            AuditService(FailingRepo()).record_decision(
                principal, _decision(True, "allowed"), action="read"
            )
        )
    assert "audit event could not be recorded" in caplog.text


class _Table:
    def __init__(self, client: _Client, name: str) -> None:
        self.client, self.name = client, name

    def insert(self, row: dict) -> _Table:
        self.client.rows.append((self.name, row))
        return self

    def execute(self) -> None:
        return None


class _Client:
    def __init__(self) -> None:
        self.rows: list[tuple[str, dict]] = []

    def table(self, name: str) -> _Table:
        return _Table(self, name)


def test_supabase_repository_inserts_into_audit_events() -> None:
    client = _Client()
    event = AuditEvent.now(
        actor_user_id="u1", actor_type="user", action="read",
        outcome="allowed", reason="allowed", organization_id=ORG,
    )
    asyncio.run(SupabaseAuditRepository(client).persist(event))
    table, row = client.rows[0]
    assert table == "audit_events"
    assert row["actor_user_id"] == "u1" and row["policy_version"] == event.policy_version


class _AccessRepo:
    async def get_organization_role(self, *, user_id, organization_id):
        return "owner"

    async def get_collection_role(self, *, user_id, collection_id):
        return "admin"

    async def list_accessible_collections(self, *, user_id, organization_id, organization_role):
        return [{"collection_id": "c1", "access_labels": []}]


def _request(client: _Client) -> SimpleNamespace:
    return SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(supabase_client=client))
    )


def test_authorize_access_audits_allowed_and_denied(monkeypatch) -> None:
    monkeypatch.setattr(StorageFactory, "access", lambda self: _AccessRepo())
    client = _Client()
    request = _request(client)

    user = Principal(user_id="u1", identity_type="user")
    scopeless_key = Principal(user_id="u1", identity_type="api_key")

    allowed = asyncio.run(deps.authorize_access(request, user, action="read"))
    denied = asyncio.run(deps.authorize_access(request, scopeless_key, action="write"))

    assert allowed.allowed and not denied.allowed
    outcomes = [(r["action"], r["outcome"], r["reason"]) for _, r in client.rows]
    assert outcomes == [
        ("read", "allowed", allowed.reason),
        ("write", "denied", "api_key_write_scope_required"),
    ]
