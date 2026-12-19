"""Unit tests for personal-first KB access and scope enforcement."""

from __future__ import annotations

import asyncio
from typing import Any

from bintu.access.service import AccessService
from bintu.access.supabase import SupabaseAccessRepository
from bintu.identity.models import Principal


class _StubAccessRepository:
    def __init__(
        self,
        *,
        role: str | None = None,
        collections: list[dict[str, object]] | None = None,
    ) -> None:
        self._role = role
        self._collections = collections if collections is not None else []

    async def get_organization_role(
        self,
        *,
        user_id: str,
        organization_id: str,
    ) -> str | None:
        return self._role

    async def list_accessible_collections(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        organization_role: str | None,
    ) -> list[dict[str, object]]:
        return list(self._collections)


class _FakeResponse:
    def __init__(self, data: Any) -> None:
        self.data = data


class _FakeQuery:
    def __init__(self, rows: Any) -> None:
        self._rows = rows

    def select(self, *_args: Any, **_kwargs: Any) -> _FakeQuery:
        return self

    def eq(self, *_args: Any, **_kwargs: Any) -> _FakeQuery:
        return self

    def is_(self, *_args: Any, **_kwargs: Any) -> _FakeQuery:
        return self

    def in_(self, *_args: Any, **_kwargs: Any) -> _FakeQuery:
        return self

    def maybe_single(self) -> _FakeQuery:
        return self

    def execute(self) -> _FakeResponse:
        return _FakeResponse(self._rows)


class _FakeSupabaseClient:
    def __init__(self, tables: dict[str, Any]) -> None:
        self._tables = tables

    def table(self, name: str) -> _FakeQuery:
        return _FakeQuery(self._tables.get(name, []))


def test_personal_access_succeeds_with_empty_collections() -> None:
    service = AccessService(_StubAccessRepository(collections=[]))
    principal = Principal(user_id="user-123", identity_type="user")

    decision = asyncio.run(
        service.authorize(
            principal,
            organization_id="   ",
            collection_id="",
        )
    )

    assert decision.allowed is True
    assert decision.reason == "authorized"
    assert decision.role == "personal"
    assert decision.organization_id is None
    assert decision.collection_id is None
    assert decision.access_context is not None
    assert decision.access_context.user_id == "user-123"
    assert decision.access_context.permitted_collection_ids == ()
    assert decision.access_context.permitted_access_labels == ()


def test_denies_missing_org_membership_and_unauthorized_collection() -> None:
    service = AccessService(
        _StubAccessRepository(
            role="member",
            collections=[{"collection_id": "col-1", "access_labels": ["internal"]}],
        )
    )
    principal = Principal(user_id="user-123", identity_type="user")

    denied_col = asyncio.run(
        service.authorize(
            principal,
            organization_id="org-1",
            collection_id="col-forbidden",
        )
    )
    assert denied_col.allowed is False
    assert denied_col.reason == "collection_access_denied"
    assert denied_col.access_context is None

    no_org_service = AccessService(_StubAccessRepository(role=None))
    denied_org = asyncio.run(
        no_org_service.authorize(
            principal,
            organization_id="org-missing",
        )
    )
    assert denied_org.allowed is False
    assert denied_org.reason == "organization_membership_required"
    assert denied_org.role is None


def test_denies_write_action_for_viewer_role_in_org() -> None:
    service = AccessService(_StubAccessRepository(role="viewer", collections=[]))
    principal = Principal(user_id="user-123", identity_type="user")

    decision = asyncio.run(
        service.authorize(
            principal,
            action="ingest",
            organization_id="org-1",
        )
    )

    assert decision.allowed is False
    assert decision.reason == "insufficient_organization_role"
    assert decision.role == "viewer"


def test_supabase_repository_handles_empty_tables_and_normalizes_collections() -> None:
    empty_repo = SupabaseAccessRepository(
        _FakeSupabaseClient({"collections": [], "collection_members": []})
    )
    assert asyncio.run(
        empty_repo.list_accessible_collections(
            user_id="user-123",
            organization_id=None,
            organization_role=None,
        )
    ) == []

    populated_repo = SupabaseAccessRepository(
        _FakeSupabaseClient(
            {
                "collections": [
                    {
                        "id": " col-a ",
                        "access_labels": [" public ", "", "public"],
                        "owner_user_id": "user-123",
                        "organization_id": None,
                    },
                    {
                        "id": "col-a",
                        "access_labels": ["ignored"],
                        "owner_user_id": "user-123",
                        "organization_id": None,
                    },
                ],
                "collection_members": [],
            }
        )
    )
    rows = asyncio.run(
        populated_repo.list_accessible_collections(
            user_id="user-123",
            organization_id=None,
            organization_role=None,
        )
    )
    assert rows == [
        {
            "collection_id": "col-a",
            "access_labels": ["public"],
            "owner_user_id": "user-123",
        }
    ]
