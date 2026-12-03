# Control Plane

The Control Plane is a JSON-backed metadata registry under `bintu/control/`.
It describes existing Bintu functionality and does not change MCP execution.

The only public MCP tools are `ingest`, `knowledge`, and `assist`. They are the
primary names in the registry and have no aliases. See [registry.md](./registry.md)
for contracts and capability boundaries.

Run `python -m bintu.control.init` from the project checkout to initialize
missing Control Plane files. Existing files are preserved unless `--force` is
passed.

## Error taxonomy

The central error catalog in `bintu/control/data/errors.json` defines stable
machine-readable codes, public-safe messages, REST statuses, MCP behavior,
retry guidance, log severity, and client-correctability. MCP tool failures use
HTTP 200 with `isError=true`; REST failures use their registered HTTP status.
Authentication uses 401, permission denial uses 403, malformed requests use
400, and internal failures use 500 or a safe availability status.

URL-safety rejections never expose policy internals or infrastructure details.

## Feature flags

Feature flags use `enabled`, `disabled`, `planned`, or `experimental`. They
default safely and are declared explicitly in `features.json`. Feature flags
never bypass authentication, permissions, URL-safety validation, or MCP routing.
The three existing public tools are enabled. `mobile_access` is marked enabled
because mobile RAG routes already exist; this metadata does not alter those
routes.

## Health

`GET /control/health` is a read-only health and readiness endpoint. It reports
the Control Plane version, registry load state, tool count, and validation state
for the registry, contracts, errors, and feature flags. Validation failures
return HTTP 503 with safe diagnostics only.

## Initialization

`python -m bintu.control.init` validates source registries before copying
missing foundation files. It preserves existing files by default and is
idempotent. `--force` deliberately overwrites existing files.

## Security boundaries

The registry is metadata only and cannot create capabilities or weaken URL
validation. Planned and disabled capabilities are not callable through MCP or REST.
Private, loopback, link-local, metadata, and encoded-loopback URLs remain
rejected by the existing extraction security path.

## Adding and deprecating tools

Add a complete tool contract to `tools.json`, add and validate its feature flag,
and add any public error codes before activation. Activation is never implicit:
set lifecycle, availability, advertisement, call authorization, and security
controls explicitly. To deprecate a tool, set `status` and
`deprecation.deprecated` appropriately and declare a replacement tool ID and
safe deprecation message.
