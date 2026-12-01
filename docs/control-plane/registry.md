# Registries

JSON registries are stored in `bintu_api/control/data/` and are validated when
loaded through `bintu_api.control.registry`.

## Registry schema

`tools.json` starts with `schema_version: "1.0.0"` and a `tools` array. Every
tool entry requires:

- `tool_id`, `public_name`, `name`, `title`, `description`, and `owner`
- `aliases`
- `version` and `contract_version` as semantic versions
- `status`, `availability`, `advertised`, and `call_authorized`
- `enabled`, `requires_auth`, `audit`, and `feature_flag`
- `capabilities`
- `input_schema_ref` and `output_schema_ref`
- `required_permissions`, `error_codes`, and `documentation_path`
- `deprecation`

Tool IDs, public names, and aliases are case-sensitive identifiers. Tool IDs
and public names must be unique. Aliases must be unique and cannot collide with
public names or other aliases.

## Lifecycle and availability

Lifecycle states are `enabled`, `planned`, `disabled`, and `deprecated`.

- `enabled`: callable and advertised.
- `planned`: metadata or roadmap only, never callable.
- `disabled`: never callable and not advertised.
- `deprecated`: callable only when explicitly configured; replacement guidance
  is required.

Availability, advertisement, call authorization, and feature flags are separate
controls. A tool remains non-callable unless every applicable control permits
it. The registry does not activate existing MCP names.

## Stable contracts

The public contract versions are:

- `assist` -> `bintu_chat`, contract `1.0.0`
- `ingest` -> `bintu_scrape_text`, contract `1.0.0`
- `knowledge` -> `bintu_assistant`, contract `1.0.0`

Aliases are metadata only. Contract schema references identify the existing
MCP definitions and outputs; they do not create or rename MCP tools.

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
