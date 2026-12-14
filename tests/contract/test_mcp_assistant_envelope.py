"""Assistant tool results must be JSON-RPC envelopes for strict MCP clients."""

import asyncio

import pytest

from bintu.mcp import streamable

BARE = {
    "content": [{"type": "text", "text": "{}"}],
    "structuredContent": {},
    "isError": False,
}


def call(name):
    return asyncio.run(streamable._tools_call_result(None, None, 7, {"name": name}))


@pytest.mark.parametrize(
    ("name", "attr"),
    [
        (streamable.ASSISTANT_TOOL_NAME, "call_assistant_tool"),
        (streamable.CHAT_TOOL_NAME, "call_chat_tool"),
    ],
)
def test_bare_tool_result_is_wrapped(monkeypatch, name, attr):
    async def fake(*args, **kwargs):
        return dict(BARE)

    monkeypatch.setattr(streamable, attr, fake)
    result = call(name)

    assert result["jsonrpc"] == "2.0"
    assert result["id"] == 7
    assert result["result"] == BARE


def test_existing_envelope_is_not_double_wrapped(monkeypatch):
    envelope = {"jsonrpc": "2.0", "id": 7, "result": dict(BARE)}

    async def fake(*args, **kwargs):
        return envelope

    monkeypatch.setattr(streamable, "call_assistant_tool", fake)
    assert call(streamable.ASSISTANT_TOOL_NAME) == envelope
