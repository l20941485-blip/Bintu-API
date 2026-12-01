"""Tests for the Control Plane initializer."""

import json
import shutil
from pathlib import Path

import pytest

from bintu_api.control.cli import initialize
from bintu_api.control.config import INITIAL_FILES
from bintu_api.control.errors import RegistryValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_init_creates_expected_directories_and_files(tmp_path: Path) -> None:
    initialize(tmp_path, template_root=PROJECT_ROOT)

    assert all((tmp_path / relative).is_file() for relative in INITIAL_FILES)
    assert (tmp_path / "bintu_api" / "control" / "data").is_dir()
    assert (tmp_path / "tests" / "control").is_dir()
    assert (tmp_path / "docs" / "control-plane").is_dir()


def test_init_creates_missing_target_root(tmp_path: Path) -> None:
    target = tmp_path / "new-project"

    initialize(target, template_root=PROJECT_ROOT)

    assert all((target / relative).is_file() for relative in INITIAL_FILES)


def test_init_is_idempotent(tmp_path: Path) -> None:
    initialize(tmp_path, template_root=PROJECT_ROOT)
    snapshot = {
        relative: (tmp_path / relative).read_bytes()
        for relative in INITIAL_FILES
    }

    initialize(tmp_path, template_root=PROJECT_ROOT)

    assert snapshot == {
        relative: (tmp_path / relative).read_bytes()
        for relative in INITIAL_FILES
    }


def test_init_skips_existing_files(tmp_path: Path) -> None:
    destination = tmp_path / INITIAL_FILES[0]
    destination.parent.mkdir(parents=True)
    destination.write_text("keep this file", encoding="utf-8")

    output = initialize(tmp_path, template_root=PROJECT_ROOT)

    assert destination.read_text(encoding="utf-8") == "keep this file"
    assert any(item == f"Skipped file: {INITIAL_FILES[0]}" for item in output)


def test_force_is_required_to_overwrite(tmp_path: Path) -> None:
    destination = tmp_path / INITIAL_FILES[0]
    destination.parent.mkdir(parents=True)
    destination.write_text("existing", encoding="utf-8")

    initialize(tmp_path, template_root=PROJECT_ROOT, force=True)

    assert destination.read_bytes() == (
        PROJECT_ROOT / INITIAL_FILES[0]
    ).read_bytes()


def test_malformed_registry_json_is_rejected_before_writing(
    tmp_path: Path,
) -> None:
    templates = tmp_path / "templates"
    for relative in INITIAL_FILES:
        template = templates / relative
        template.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PROJECT_ROOT / relative, template)
    malformed = templates / "bintu_api" / "control" / "data" / "tools.json"
    malformed.write_text("{", encoding="utf-8")

    with pytest.raises(RegistryValidationError, match="invalid JSON"):
        initialize(
            tmp_path / "target",
            template_root=templates,
        )

    assert not (tmp_path / "target").exists()


def test_force_replaces_existing_registry_data(tmp_path: Path) -> None:
    initialize(tmp_path, template_root=PROJECT_ROOT)
    destination = tmp_path / "bintu_api" / "control" / "data" / "tools.json"
    destination.write_text(json.dumps({"tools": []}), encoding="utf-8")

    initialize(tmp_path, template_root=PROJECT_ROOT, force=True)

    assert json.loads(destination.read_text(encoding="utf-8"))["tools"][0]["name"] == "assist"
