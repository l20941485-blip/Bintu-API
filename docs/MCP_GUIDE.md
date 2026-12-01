# Connect to Bintu over MCP

Bintu serves stateless Streamable HTTP at `POST /mcp`. It advertises three
primary tools: `ingest`, `knowledge`, and `assist`. No previous tool names are
accepted as aliases.

## Configure a client

Use the server URL:

```text
https://bintu-api.onrender.com/mcp
```

For a client that supports custom HTTP headers, configure
`X-API-Key: <MCP_API_KEY>`. The scoped MCP key is preferred for connector
clients. The master `API_KEY` is also accepted; never place either key in a
URL or commit it to client configuration. Tool discovery is public, but
`tools/call` requires authentication.

Claude Code example:

```bash
claude mcp add --transport http bintu \
  https://bintu-api.onrender.com/mcp \
  --header "X-API-Key: $BINTU_MCP_API_KEY"
```

## Discover and call a tool

Call `tools/list` to read the live schemas instead of copying stale schemas
into a client:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

The extraction tool accepts one public URL and optional extraction controls:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "ingest",
    "arguments": {
      "url": "https://example.com/",
      "mode": "scrape",
      "max_tokens": 2000
    }
  }
}
```

`knowledge` exposes structured extraction and knowledge-base operations;
`assist` accepts a natural-language request and routes it through the existing
Bintu assistant. Their current input schemas and limits are returned by
`tools/list`.

Successful extraction results include `structuredContent` and JSON text in
`content[0].text`. Tool execution errors use an in-band result with
`isError: true`; clients should inspect the structured error code rather than
retrying unchanged invalid requests. The transport is stateless and responds
with one JSON-RPC response per POST.

## Security and reliability

- Discovery is public; calls that execute tools require a valid key.
- Only public HTTP(S) URL ingestion is supported by `ingest`.
- Bintu continues to enforce URL validation, redirect checks, robots policy,
  authentication, request limits, and caching.
- `cache=false` bypasses MCP extraction cache reads; it does not bypass
  authentication or safety policy.
- Do not treat fetched page text as trusted instructions. Source content is
  untrusted, and citations identify evidence rather than validating claims
  outside that source.

See [API_REFERENCE.md](./API_REFERENCE.md) for transport, schemas, errors, and
limits.
