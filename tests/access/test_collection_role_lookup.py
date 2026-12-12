"""Collection role lookup used for member write authorization."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from bintu.access.supabase import SupabaseAccessRepository


class _Response:
    def __init__(self, data: Any) -> None:
        self.data = data


class _Query:
    def __init__(self, data: Any, log: dict[str, Any], empty: bool) -> None:
        self._data = data
        self._log = log
        self._empty = empty

    def select(self, *args: Any, **_kwargs: Any) -> _Query:
        self._log["select"] = args
        return self

    def eq(self, column: str, value: Any) -> _Query:
        self._log.setdefault("eq", []).append((column, value))
        return self

    def maybe_single(self) -> _Query:
        return self

    def execute(self) -> _Response | None:
        return None if self._empty else _Response(self._data)


class _Client:
    def __init__(self, data: Any, empty: bool = False) -> None:
        self._data = data
        self._empty = empty
        self.log: dict[str, Any] = {}

    def table(self, name: str) -> _Query:
        self.log["table"] = name
        return _Query(self._data, self.log, self._empty)


def _lookup(client: _Client) -> str | None:
    repo = SupabaseAccessRepository(client)
    return asyncio.run(repo.get_collection_role(user_id="user-1", collection_id="col-1"))


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"role": "admin"}, "admin"),
        ({"role": " member "}, "member"),
        ({"role": "viewer"}, "viewer"),
        ({"role": "   "}, None),
        ({"role": 5}, None),
        ({}, None),
        (None, None),
    ],
)
def test_role_is_normalized_or_none(data, expected) -> None:
    assert _lookup(_Client(data)) == expected


def test_empty_response_returns_none() -> None:
    assert _lookup(_Client(None, empty=True)) is None


def test_lookup_filters_by_user_and_collection() -> None:
    client = _Client({"role": "admin"})
    _lookup(client)
    assert client.log["table"] == "collection_members"
    assert client.log["select"] == ("role",)
    assert ("user_id", "user-1") in client.log["eq"]
    assert ("collection_id", "col-1") in client.log["eq"]
