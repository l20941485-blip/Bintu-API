"""Paths and file lists used by the Control Plane registry and initializer."""

from pathlib import Path

CONTROL_DIR = Path(__file__).resolve().parent
DATA_DIR = CONTROL_DIR / "data"

REGISTRY_FILES = {
    "features": "features.json",
    "tools": "tools.json",
    "errors": "errors.json",
    "policies": "policies.json",
    "documentation": "documentation.json",
    "releases": "releases.json",
}

INITIAL_FILES = (
    "bintu_api/control/__init__.py",
    "bintu_api/control/init.py",
    "bintu_api/control/cli.py",
    "bintu_api/control/config.py",
    "bintu_api/control/registry.py",
    "bintu_api/control/features.py",
    "bintu_api/control/tools.py",
    "bintu_api/control/errors.py",
    "bintu_api/control/policies.py",
    "bintu_api/control/documentation.py",
    "bintu_api/control/releases.py",
    "bintu_api/control/scaffolding.py",
    "bintu_api/control/health.py",
    "bintu_api/control/data/features.json",
    "bintu_api/control/data/tools.json",
    "bintu_api/control/data/errors.json",
    "bintu_api/control/data/policies.json",
    "bintu_api/control/data/documentation.json",
    "bintu_api/control/data/releases.json",
    "tests/control/__init__.py",
    "tests/control/test_control_init.py",
    "tests/control/test_registry.py",
    "tests/control/test_scaffolding.py",
    "docs/control-plane/README.md",
    "docs/control-plane/registry.md",
    "docs/control-plane/scaffolding.md",
)
