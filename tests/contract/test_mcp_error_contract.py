"""Test Mcp Error Contract for Bintu.

This module owns a focused responsibility within the service and must remain isolated from unrelated transport or persistence concerns.

Important boundaries, invariants, and compatibility notes are documented here so the module stays focused on its owned behavior without drifting into unrelated routing or storage concerns.
"""

import pytest
from fastapi.testclient import TestClient

from bintu_api.mcp import TOOL_NAME
from bintu_api.settings import Settings
from main import create_app


@pytest.fixture
def client():
    application = create_app(
        Settings(
            api_key="test-rest-key",
            rapidapi_proxy_secret="",
            mcp_api_key="test-mcp-key",
        )
    )
    return TestClient(application)


def _post(client, payload):
    return client.post(
        "/mcp/tools/call",
        headers={"X-API-Key": "test-mcp-key"},
        json=payload,
    )


def test_unknown_tool_uses_error_contract(client):
    response = _post(
        client,
        {
            "name": "not_a_real_tool",
            "arguments": {"url": "https://example.com"},
        },
    )

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == "unknown_tool"
    assert detail["message"] == "Unknown MCP tool: not_a_real_tool."
    assert detail["hint"] == "Use a supported tool: bintu_scrape_text, bintu_assistant, or bintu_chat."


def test_invalid_arguments_uses_error_contract(client):
    response = _post(
        client,
        {
            "name": TOOL_NAME,
            "arguments": {},
        },
    )

    assert response.status_code == 400
    detail = response.json()["detail"]
    assert detail["code"] == "invalid_tool_arguments"
    assert detail["message"] == "The tool arguments are invalid."
    assert detail["hint"] == "Check the tool input schema and retry."
    assert isinstance(detail["errors"], list)





def test_gateway_502_and_504_map_to_retryable_tool_errors():
    from bintu_api.api import mcp_adapter
    from bintu_api.mcp.protocol import _tool_error_for_extraction_exception

    err_502 = _tool_error_for_extraction_exception(mcp_adapter.UpstreamHTTPError(502, "Bad Gateway"))
    assert err_502.code == "upstream_service_unavailable"
    assert err_502.retryable is True
    assert err_502.retry_with == "retry_after_delay"

    err_504 = _tool_error_for_extraction_exception(mcp_adapter.UpstreamHTTPError(504, "Gateway Timeout"))
    assert err_504.code == "upstream_timeout"
    assert err_504.retryable is True
    assert err_504.retry_with == "retry_later"


def test_tool_errors_match_canonical_retry_policy():
    from bintu_api.api import mcp_adapter
    from bintu_api.errors.tool_errors import retry_policy_for_code
    from bintu_api.mcp.protocol import _tool_error_for_extraction_exception

    samples = [
        mcp_adapter.UpstreamHTTPError(429, "Too Many Requests"),
        mcp_adapter.UpstreamHTTPError(502, "Bad Gateway"),
        mcp_adapter.UpstreamHTTPError(503, "Service Unavailable"),
        mcp_adapter.UpstreamHTTPError(504, "Gateway Timeout"),
        mcp_adapter.UpstreamHTTPError(403, "Forbidden"),
        mcp_adapter.UpstreamRenderError("Render failed"),
        TimeoutError("Timed out"),
        ConnectionError("Connection refused"),
    ]
    for exc in samples:
        err = _tool_error_for_extraction_exception(exc)
        expected_retryable, expected_retry_with = retry_policy_for_code(err.code)
        assert err.retryable is expected_retryable
        assert err.retry_with == expected_retry_with
