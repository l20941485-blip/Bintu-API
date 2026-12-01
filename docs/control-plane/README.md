# Control Plane

The Control Plane is a JSON-backed metadata registry under `bintu_api/control/`.
Its tool aliases are metadata only; this package does not register or change
MCP tools.

The tools registry includes `assist`, `ingest`, and `knowledge` metadata. Their
aliases map to `bintu_chat`, `bintu_scrape_text`, and `bintu_assistant`
respectively. See [registry.md](./registry.md) for the target tool and planned
capability details.

Run `python -m bintu_api.control.init` from the project checkout to initialize
missing Control Plane files. Existing files are preserved unless `--force` is
passed.
