"""Tests for public Control Plane tool metadata."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bintu_api.control.errors import UnknownToolError
from bintu_api.control.registry import (
    get_features,
    get_tool_metadata,
    is_tool_callable,
    list_aliases,
    list_tools,
    resolve_tool_alias,
)
from main import create_app

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TOOLS_JSON = PROJECT_ROOT / "bintu_api" / "control" / "data" / "tools.json"


@pytest.mark.parametrize(
    ("alias", "tool_name"),
    [
        ("bintu_chat", "assist"),
        ("bintu_scrape_text", "ingest"),
        ("bintu_assistant", "knowledge"),
    ],
)
def test_tool_aliases_resolve(alias: str, tool_name: str) -> None:
    assert resolve_tool_alias(alias) == tool_name


@pytest.mark.parametrize("tool_name", ["assist", "ingest", "knowledge"])
def test_get_tool_metadata_returns_metadata(tool_name: str) -> None:
    metadata = get_tool_metadata(tool_name)
    assert metadata["name"] == tool_name
    assert metadata["title"]
    assert metadata["description"]
    assert metadata["status"]
    assert isinstance(metadata["aliases"], list)
    assert isinstance(metadata["enabled"], bool)
    assert isinstance(metadata["planned_capabilities"], list)
    assert isinstance(metadata["required_permissions"], list)
    assert isinstance(metadata["error_codes"], list)
    assert metadata["documentation_path"]


def test_unknown_tool_raises_typed_error() -> None:
    with pytest.raises(UnknownToolError, match="Unknown Control Plane tool"):
        get_tool_metadata("Assist")


def test_unknown_alias_returns_none() -> None:
    assert resolve_tool_alias("BINTU_CHAT") is None
    assert resolve_tool_alias("unknown_alias") is None


def test_list_tools_returns_all_three_tools() -> None:
    assert [tool["name"] for tool in list_tools()] == [
        "assist",
        "ingest",
        "knowledge",
    ]


def test_list_aliases_returns_three_mappings() -> None:
    assert list_aliases() == {
        "bintu_chat": "assist",
        "bintu_scrape_text": "ingest",
        "bintu_assistant": "knowledge",
    }


def test_ingest_is_disabled_and_planned_capabilities_are_metadata_only() -> None:
    ingest = get_tool_metadata("ingest")
    assert ingest["enabled"] is False
    assert "url_ingestion" in ingest["planned_capabilities"]
    assert "document_upload" in ingest["planned_capabilities"]
    assert "batch_ingestion" in ingest["planned_capabilities"]


def test_mobile_access_and_document_ingestion_remain_disabled() -> None:
    features = get_features()
    assert features["ingestion"]["url"]["enabled"] is True
    assert features["ingestion"]["document"]["enabled"] is False
    assert features["ingestion"]["batch"]["enabled"] is False
    assert features["mobile_access"]["enabled"] is False


def test_exact_source_citations_remain_required() -> None:
    citations = get_features()["citations"]
    assert citations["enabled"] is True
    assert citations["exact_source_spans_required"] is True


def test_tools_registry_json_is_valid() -> None:
    data = json.loads(TOOLS_JSON.read_text(encoding="utf-8"))
    assert len(data["tools"]) == 3


def test_lifecycle_callable_policy() -> None:
    assert is_tool_callable("assist") is True
    assert is_tool_callable("ingest") is False
    assert is_tool_callable("knowledge") is False
    assert is_tool_callable("unknown") is False


def test_future_public_names_are_not_mcp_calls() -> None:
    client = TestClient(create_app())
    response = client.get("/mcp/tools")
    assert response.status_code == 200
    advertised_names = {tool["name"] for tool in response.json()["tools"]}
    assert not {"assist", "ingest", "knowledge"} & advertised_names


def test_control_health_is_healthy() -> None:
    response = TestClient(create_app()).get("/control/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == "1.0.0"
    assert payload["registry_loaded"] is True
    assert payload["tools_registered"] == 3
    assert payload["checks"] == {
        "registry": "ok",
        "contracts": "ok",
        "errors": "ok",
        "feature_flags": "ok",
    }


def test_control_health_is_safe_when_registry_is_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    import bintu_api.control.health as health_module

    def fail_registry(*args: object, **kwargs: object) -> None:
        raise ValueError("sensitive internal detail")

    monkeypatch.setattr(health_module, "get_tools", fail_registry)
    response = health_module.control_health()
    assert response.status_code == 503
    payload = response.body
    assert b"sensitive internal detail" not in payload
