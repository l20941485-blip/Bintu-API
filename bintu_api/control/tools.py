"""Public tool registry accessors."""

from pathlib import Path
from typing import Any

from bintu_api.control.registry import get_tools


def get_tool_by_alias(
    alias: str,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Resolve registry metadata by alias without invoking an MCP tool."""
    for tool in get_tools(data_dir)["tools"]:
        if tool["alias"] == alias:
            return tool
    raise KeyError(f"No Control Plane tool is registered with alias '{alias}'.")


__all__ = ["get_tool_by_alias", "get_tools"]
