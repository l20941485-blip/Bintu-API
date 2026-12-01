# Control Plane

The Control Plane is a JSON-backed metadata registry under `bintu_api/control/`.
Its tool aliases are metadata only; this package does not register or change
MCP tools.

Run `python -m bintu_api.control.init` from the project checkout to initialize
missing Control Plane files. Existing files are preserved unless `--force` is
passed.
