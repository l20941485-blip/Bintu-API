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
    assert len(get_error_catalog()["errors"]) == 3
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

    with pytest.raises(RegistryValidationError, match="Duplicate tool name"):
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
