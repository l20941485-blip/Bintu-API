# Registries

JSON registries are stored in `bintu_api/control/data/` and are validated when
loaded through `bintu_api.control.registry`.

## Tool metadata

The tools registry defines future public tool names and their metadata-only
aliases:

- `assist` maps to the existing `bintu_chat` MCP tool.
- `ingest` maps to the existing `bintu_scrape_text` MCP tool.
- `knowledge` maps to the existing `bintu_assistant` MCP tool.

These aliases are metadata only. They do not rename, register, activate, or
redirect MCP tools. Existing MCP endpoints, protocol behavior, routes, and
streamable transport remain unchanged.

`ingest` is disabled. URL ingestion, document upload, and batch ingestion are
recorded as planned capabilities only. Document upload and batch ingestion are
disabled and not implemented. URL ingestion remains enabled in the feature
registry. Mobile access and new MCP endpoints are not introduced. Knowledge
metadata remains disabled while exact-source citation requirements stay active.

## Adding tool metadata safely

Add a tool entry to `bintu_api/control/data/tools.json` with `name`, `title`,
`description`, `status`, `aliases`, `enabled`, `planned_capabilities`,
`required_permissions`, `error_codes`, and `documentation_path`. Keep names
case-sensitive and aliases exact. Preserve an alias as metadata only unless an
explicit, separate activation change is approved.

Validate changes with `python -m bintu_api.control.init` and
`pytest tests/control -q`. Do not encode implementation or MCP route activation
inside the registry.

Policy role entries currently contain no permission assignments. This registry
defines names and validates assignments if they are added later.
