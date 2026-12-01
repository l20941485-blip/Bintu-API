"""Tests for public Control Plane tool metadata."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bintu.control.errors import UnknownToolError
from bintu.control.registry import (
    get_features,
    get_tool_metadata,
    is_tool_callable,
    list_aliases,
    list_tools,
    resolve_tool_alias,
)
from bintu.mcp.assistant import ASSISTANT_TOOL_NAME, CHAT_TOOL_NAME
from bintu.mcp.schemas import TOOL_NAME
from bintu.settings import Settings
from main import create_app

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TOOLS_JSON = PROJECT_ROOT / "bintu" / "control" / "data" / "tools.json"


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
    assert resolve_tool_alias("unknown_alias") is None


def test_list_tools_returns_all_three_tools() -> None:
    assert [tool["name"] for tool in list_tools()] == [
        "assist",
        "ingest",
        "knowledge",
    ]


def test_list_aliases_is_empty() -> None:
    assert list_aliases() == {}


def test_ingest_only_exposes_existing_url_ingestion() -> None:
    ingest = get_tool_metadata("ingest")
    assert ingest["enabled"] is True
    assert ingest["capabilities"] == ["url_ingestion"]
    assert set(ingest["planned_capabilities"]) == {
        "document_upload",
        "batch_ingestion",
    }


def test_mobile_access_is_reported_enabled_and_new_ingestion_is_planned() -> None:
    features = get_features()
    assert features["ingestion"]["url"]["enabled"] is True
    assert features["ingestion"]["document"]["enabled"] is False
    assert features["ingestion"]["batch"]["enabled"] is False
    assert features["mobile_access"]["enabled"] is True


def test_exact_source_citations_remain_required() -> None:
    citations = get_features()["citations"]
    assert citations["enabled"] is True
    assert citations["exact_source_spans_required"] is True


def test_tools_registry_json_is_valid() -> None:
    data = json.loads(TOOLS_JSON.read_text(encoding="utf-8"))
    assert len(data["tools"]) == 3
    assert {tool["public_name"] for tool in data["tools"]} == {
        "ingest",
        "knowledge",
        "assist",
    }
    assert all(tool["owner"] == "bintu" for tool in data["tools"])
    assert all(not tool["aliases"] for tool in data["tools"])


def test_registry_feature_flags_and_mcp_implementations_agree() -> None:
    features = get_features()
    assert features["feature_flags"]["tool.ingest"]["state"] == "enabled"
    assert features["feature_flags"]["tool.knowledge"]["state"] == "enabled"
    assert features["feature_flags"]["tool.assist"]["state"] == "enabled"
    assert TOOL_NAME == "ingest"
    assert ASSISTANT_TOOL_NAME == "knowledge"
    assert CHAT_TOOL_NAME == "assist"


def test_registry_docs_describe_primary_names_and_capability_limits() -> None:
    docs = (PROJECT_ROOT / "docs" / "control-plane" / "registry.md").read_text(
        encoding="utf-8"
    )
    assert "`ingest`" in docs
    assert "`knowledge`" in docs
    assert "`assist`" in docs
    assert "`document_upload`" in docs
    assert "`batch_ingestion`" in docs


def test_application_starts_with_renamed_package() -> None:
    client = TestClient(
        create_app(
            Settings(
                api_key="",
                rapidapi_proxy_secret="",
                require_auth=False,
            )
        )
    )
    assert client.get("/control/health").status_code == 200


def test_lifecycle_callable_policy() -> None:
    assert is_tool_callable("assist") is True
    assert is_tool_callable("ingest") is True
    assert is_tool_callable("knowledge") is True
    assert is_tool_callable("unknown") is False


def test_discovery_lists_only_product_tool_names() -> None:
    client = TestClient(create_app())
    response = client.get("/mcp/tools")
    assert response.status_code == 200
    advertised_names = {tool["name"] for tool in response.json()["tools"]}
    assert advertised_names == {"ingest", "knowledge", "assist"}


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
    import bintu.control.health as health_module

    def fail_registry(*args: object, **kwargs: object) -> None:
        raise ValueError("sensitive internal detail")

    monkeypatch.setattr(health_module, "get_tools", fail_registry)
    response = health_module.control_health()
    assert response.status_code == 503
    payload = response.body
    assert b"sensitive internal detail" not in payload
