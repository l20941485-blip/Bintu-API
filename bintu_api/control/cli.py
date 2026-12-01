"""Initialize the Control Plane files without overwriting by default."""

import argparse
import shutil
import sys
from pathlib import Path

from bintu_api.control.config import INITIAL_FILES
from bintu_api.control.errors import RegistryValidationError
from bintu_api.control.registry import validate_all_registries


def initialize(
    root: str | Path | None = None,
    *,
    force: bool = False,
    template_root: str | Path | None = None,
) -> list[str]:
    """Copy the Control Plane file set, preserving existing files by default."""
    source_root = (
        Path(template_root).resolve()
        if template_root is not None
        else Path(__file__).resolve().parents[2]
    )
    target_root = Path(root).resolve() if root is not None else source_root

    missing_templates = [
        relative for relative in INITIAL_FILES
        if not (source_root / relative).is_file()
    ]
    if missing_templates:
        raise FileNotFoundError(
            "Control Plane templates are missing: "
            + ", ".join(missing_templates)
        )

    validate_all_registries(source_root / "bintu_api" / "control" / "data")

    required_directories: set[Path] = set()
    for relative in INITIAL_FILES:
        parent = (target_root / relative).parent
        while parent != target_root:
            required_directories.add(parent)
            parent = parent.parent
    required_directories.add(target_root)

    output: list[str] = []
    for directory in sorted(
        required_directories,
        key=lambda item: (len(item.parts), str(item)),
    ):
        relative = directory.relative_to(target_root)
        if directory.is_dir():
            message = f"Skipped directory: {relative}"
        elif directory.exists():
            raise FileExistsError(f"Expected a directory but found a file: {directory}")
        else:
            directory.mkdir(parents=directory == target_root)
            message = f"Created directory: {relative}"
        print(message)
        output.append(message)

    for relative in INITIAL_FILES:
        source = source_root / relative
        destination = target_root / relative
        if destination.exists() and not destination.is_file():
            raise FileExistsError(
                f"Expected a file but found a non-file path: {destination}"
            )
        exists = destination.is_file()
        if (exists and not force) or source.resolve() == destination.resolve():
            message = f"Skipped file: {relative}"
        else:
            shutil.copyfile(source, destination)
            message = (
                f"Overwrote file: {relative}"
                if exists
                else f"Created file: {relative}"
            )
        print(message)
        output.append(message)
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Initialize the Bintu Control Plane files."
    )
    parser.add_argument(
        "--root",
        type=Path,
        help="Target project directory (defaults to the current package project).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite files that already exist.",
    )
    arguments = parser.parse_args(argv)
    try:
        initialize(arguments.root, force=arguments.force)
    except (OSError, RegistryValidationError) as error:
        print(f"Initialization failed: {error}", file=sys.stderr)
        return 1
    return 0
