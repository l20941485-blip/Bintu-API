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
    "bintu/control/__init__.py",
    "bintu/control/init.py",
    "bintu/control/cli.py",
    "bintu/control/config.py",
    "bintu/control/registry.py",
    "bintu/control/features.py",
    "bintu/control/tools.py",
    "bintu/control/errors.py",
    "bintu/control/policies.py",
    "bintu/control/documentation.py",
    "bintu/control/releases.py",
    "bintu/control/scaffolding.py",
    "bintu/control/health.py",
    "bintu/control/data/features.json",
    "bintu/control/data/tools.json",
    "bintu/control/data/errors.json",
    "bintu/control/data/policies.json",
    "bintu/control/data/documentation.json",
    "bintu/control/data/releases.json",
    "tests/control/__init__.py",
    "tests/control/test_control_init.py",
    "tests/control/test_registry.py",
    "tests/control/test_scaffolding.py",
    "docs/control-plane/README.md",
    "docs/control-plane/registry.md",
    "docs/control-plane/scaffolding.md",
)
