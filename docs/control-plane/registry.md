# Control Plane registries

The JSON registries under `bintu/control/data/` are the source of truth for
Bintu tool metadata. They are validated by `bintu.control.registry` and loaded
without changing MCP routing or implementation behavior.

## Tool contracts

`tools.json` uses schema version `1.0.0`. Each tool records its stable ID and
public name, aliases, semantic version, contract version, lifecycle and
availability, owner, capabilities, input/output schema references,
authentication and audit requirements, permissions, error codes, feature flag,
and deprecation policy.

The active public contracts are:

| Public name | Implementation | Capability | Contract |
| --- | --- | --- | --- |
| `ingest` | Existing single-URL extraction | `url_ingestion` | `1.0.0` |
| `knowledge` | Existing knowledge assistant | `knowledge_assistance` | `1.0.0` |
| `assist` | Existing conversational assistant | `conversational_assistance` | `1.0.0` |

Each public name is primary. `aliases` is an empty array for every current
tool; no historical tool names are registered or accepted.

Ingestion is limited to the existing public URL extraction. `document_upload`
and `batch_ingestion` are explicitly planned capabilities and are not callable.

## Lifecycle and availability

Supported lifecycle states are `enabled`, `planned`, `disabled`, and
`deprecated`.

- `enabled` tools are available, advertised, authorized, and have an enabled
  feature flag.
- `planned` tools are metadata only and cannot be advertised or called.
- `disabled` tools are not advertised or callable.
- `deprecated` tools require a replacement ID and guidance. Callability must
  also be explicitly configured.

Availability, advertisement, authorization, and feature-flag state are
validated independently. A lifecycle or feature flag does not bypass existing
authentication, rate limits, URL validation, robots policy, or other security
checks.

## Versioning and safe changes

Tool `version` and `contract_version` use semantic versioning. Change the
contract version when the public input/output contract changes; do not silently
repurpose a version. Keep schema references pointed at actual implementation
schemas.

To add a tool, add a fully specified entry, validate identifiers, capabilities,
schemas, permissions, feature flags, and error codes, and add focused tests
before enabling advertisement or calls. Do not register an alias to another
tool's public name.

To deprecate a tool, set its lifecycle to `deprecated`, provide a replacement
tool ID and human-safe message, and explicitly configure availability and
callability if it must remain callable.
