"""Tests for Control Plane registry loading and validation."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bintu_api.control.errors import RegistryValidationError
from bintu_api.control.registry import (
    get_documentation,
    get_error_catalog,
    get_features,
    get_policies,
    get_releases,
    get_tools,
)
from bintu_api.control.tools import get_tool_by_alias

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "bintu_api" / "control" / "data"


def _copy_data(tmp_path: Path) -> Path:
    destination = tmp_path / "data"
    shutil.copytree(DATA_DIR, destination)
    return destination


def _write_json(data_dir: Path, filename: str, data: Any) -> None:
    (data_dir / filename).write_text(
        json.dumps(data),
        encoding="utf-8",
    )


def test_registry_loads_all_registries() -> None:
    assert get_features()["chunking"]["default_chunk_size"] == 1000
    assert len(get_tools()["tools"]) == 3
    assert len(get_error_catalog()["errors"]) >= 17
    assert len(get_policies()["permissions"]) == 14
    assert len(get_documentation()["templates"]) == 3
    assert get_releases()["releases"] == []


@pytest.mark.parametrize(
    ("alias", "name"),
    [
        ("bintu_chat", "assist"),
        ("bintu_scrape_text", "ingest"),
        ("bintu_assistant", "knowledge"),
    ],
)
def test_tool_alias_resolves_registry_metadata(alias: str, name: str) -> None:
    assert get_tool_by_alias(alias)["name"] == name


def test_duplicate_tool_names_are_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))
    data["tools"].append(dict(data["tools"][0], alias="another_alias"))
    _write_json(data_dir, "tools.json", data)

    with pytest.raises(RegistryValidationError, match="Duplicate tool_id"):
        get_tools(data_dir)


def test_duplicate_error_codes_are_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "errors.json").read_text(encoding="utf-8"))
    data["errors"].append(dict(data["errors"][0]))
    _write_json(data_dir, "errors.json", data)

    with pytest.raises(RegistryValidationError, match="Duplicate error code"):
        get_error_catalog(data_dir)


def test_unknown_permissions_are_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "policies.json").read_text(encoding="utf-8"))
    data["roles"]["viewer"].append("knowledge:unknown")
    _write_json(data_dir, "policies.json", data)

    with pytest.raises(RegistryValidationError, match="unknown permissions"):
        get_policies(data_dir)


def test_missing_required_fields_are_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    _write_json(data_dir, "errors.json", {"errors": [{"code": "incomplete"}]})

    with pytest.raises(RegistryValidationError, match="user_message"):
        get_error_catalog(data_dir)


def test_required_error_taxonomy_is_complete() -> None:
    catalog = get_error_catalog()
    codes = {item["code"] for item in catalog["errors"]}
    required = {
        "invalid_request",
        "unauthorized",
        "forbidden",
        "not_found",
        "conflict",
        "rate_limited",
        "url_safety_rejected",
        "unsupported_url_scheme",
        "invalid_url",
        "ingestion_failed",
        "knowledge_unavailable",
        "contract_violation",
        "feature_disabled",
        "tool_unavailable",
        "internal_error",
    }
    assert required.issubset(codes)


def test_duplicate_public_names_are_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))
    data["tools"][1]["public_name"] = data["tools"][0]["public_name"]
    _write_json(data_dir, "tools.json", data)
    with pytest.raises(RegistryValidationError, match="public_name"):
        get_tools(data_dir)


def test_alias_public_name_collision_is_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))
    data["tools"][1]["public_name"] = "bintu_chat"
    data["tools"][1]["name"] = "bintu_chat"
    data["tools"][1]["tool_id"] = "bintu_chat"
    _write_json(data_dir, "tools.json", data)
    with pytest.raises(RegistryValidationError, match=r"collides|collision"):
        get_tools(data_dir)


def test_invalid_lifecycle_is_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))
    data["tools"][0]["status"] = "retired"
    _write_json(data_dir, "tools.json", data)
    with pytest.raises(RegistryValidationError, match="status"):
        get_tools(data_dir)


def test_invalid_capability_is_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))
    data["tools"][0]["capabilities"].append("mobile_access")
    _write_json(data_dir, "tools.json", data)
    with pytest.raises(RegistryValidationError, match="invalid names"):
        get_tools(data_dir)


def test_invalid_semver_is_rejected(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))
    data["tools"][0]["contract_version"] = "v1"
    _write_json(data_dir, "tools.json", data)
    with pytest.raises(RegistryValidationError, match="semantic version"):
        get_tools(data_dir)


def test_deprecated_tool_requires_replacement(tmp_path: Path) -> None:
    data_dir = _copy_data(tmp_path)
    data = json.loads((data_dir / "tools.json").read_text(encoding="utf-8"))
    data["tools"][0]["status"] = "deprecated"
    data["tools"][0]["deprecation"]["deprecated"] = True
    data["tools"][0]["deprecation"]["replacement_tool_id"] = None
    _write_json(data_dir, "tools.json", data)
    with pytest.raises(
        RegistryValidationError,
        match="replacement_tool_id is required",
    ):
        get_tools(data_dir)
