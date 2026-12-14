"""MCP knowledge writes must authorize as write actions so key scopes apply."""

import asyncio

import pytest

from bintu.mcp import assistant


@pytest.mark.parametrize(
    ("operation", "expected"),
    [
        ("delete", "delete"),
        ("refresh", "refresh"),
        ("list", "access"),
        ("inspect", "access"),
        (None, "access"),
    ],
)
def test_manage_operation_maps_to_access_action(operation, expected):
    assert assistant._manage_access_action(operation) == expected


def test_resolver_forwards_action(monkeypatch):
    seen = {}

    async def fake_principal(request):
        return object()

    async def fake_authorize(request, principal, **kwargs):
        seen.update(kwargs)
        return "decision"

    monkeypatch.setattr(assistant, "authenticate_principal", fake_principal)
    monkeypatch.setattr(assistant, "authorize_access", fake_authorize)
    monkeypatch.setattr(assistant, "require_access_context", lambda d: d)

    asyncio.run(
        assistant._resolve_knowledge_access_context(
            None, organization_id=None, collection_id=None, action="ingest"
        )
    )
    assert seen["action"] == "ingest"


def test_resolver_defaults_to_read_access(monkeypatch):
    seen = {}

    async def fake_principal(request):
        return object()

    async def fake_authorize(request, principal, **kwargs):
        seen.update(kwargs)
        return "decision"

    monkeypatch.setattr(assistant, "authenticate_principal", fake_principal)
    monkeypatch.setattr(assistant, "authorize_access", fake_authorize)
    monkeypatch.setattr(assistant, "require_access_context", lambda d: d)

    asyncio.run(
        assistant._resolve_knowledge_access_context(
            None, organization_id=None, collection_id=None
        )
    )
    assert seen["action"] == "access"
