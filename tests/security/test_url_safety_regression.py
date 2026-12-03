from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

import bintu.mcp.http_api as mcp_http_api
from main import create_app


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "http://127.0.0.1",
        "http://localhost",
        "http://169.254.169.254",
        "http://[::1]",
        "http://2130706433",
        "http://0177.0.0.1",
    ],
)
def test_private_and_metadata_addresses_are_rejected(unsafe_url: str) -> None:
    client = TestClient(create_app())

    with patch.object(
        mcp_http_api,
        "verify_mcp_api_access",
        return_value=None,
    ):
        response = client.post(
        "/mcp/tools/call",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        json={
                "name": "ingest",
                "arguments": {"url": unsafe_url},
            },
        )

    assert response.status_code == 200

    payload = response.json()

    assert payload["isError"] is True
    assert payload["content"]
    assert payload["structuredContent"]["error"]["code"] == "invalid_or_unsafe_url"
