# API reference

This reference describes the deployed Bintu REST and MCP interfaces. For
interactive testing, use `/docs`; the live OpenAPI document is at
`/openapi.json`.

## Base URL and authentication

```text
https://bintu-api.onrender.com
```

| Surface | Authentication |
|---|---|
| REST scrape and metrics | Master `API_KEY` in `X-API-Key`, or configured RapidAPI proxy authentication |
| MCP discovery | No credential for `initialize`, `tools/list`, and `ping` |
| MCP tool execution | Scoped `MCP_API_KEY` or master `API_KEY` in `X-API-Key` or `Authorization: Bearer` |
| Mobile scrape | Supabase user access token in `Authorization: Bearer`; verified email required |
| Reader | Master `API_KEY` in `X-API-Key`, or a verified RapidAPI subscriber identity |

An MCP-scoped key does not grant REST access. Never put credentials in a URL
or source code.

## REST endpoints

### `GET /`

Returns service status and the relative path to API documentation.

### `GET /healthz`

Unauthenticated health and deployment metadata, including `status`, `version`,
and, when supplied by Render, `commit` and `environment`.

### `GET /version`

Returns non-secret service configuration, including version, fetch limits,
rate limits, and cache TTL.

### `GET /metrics`

Returns Prometheus metrics. Requires the same service authentication as REST.

### `GET /api/v1/scrape/text`

Extracts readable text from a public HTML or XHTML page.

| Query parameter | Type | Default | Description |
|---|---|---:|---|
| `url` | string | required | Absolute public HTTP(S) URL |
| `max_tokens` | integer | 6000 | Approximate response budget; 100–50,000 |
| `sections` | array of strings | none | Optional exact heading selectors. Applies only to text extraction; selectors are whitespace- and case-normalized, deduplicated, and returned in document order. |
| `include_nav` | boolean | false | Preserve navigation elements |
| `include_header` | boolean | false | Preserve header elements |
| `include_footer` | boolean | false | Preserve footer elements |
| `render_js` | boolean | false | Request browser rendering; disabled unless enabled by the operator |
| `links` | string | `inline` | `inline`, `footnotes`, or `false` |
| `footnote_url_policy` | string | `truncated` | `truncated` caps over-limit footnote destinations as non-clickable text; `full` preserves complete destinations. Applies only when `links=footnotes` |
| `max_footnote_url_length` | integer | 100 | Positive maximum URL length for footnote labels and, with the `truncated` policy, destinations. Applies only when `links=footnotes` |
| `skip_cache` | boolean | false | Bypass cache reads |
| `persist` | boolean | true | Allow a fresh successful result to be written to persistent cache |

Footnotes deduplicate equivalent destinations and cap their visible labels at
`max_footnote_url_length`. The default `footnote_url_policy=truncated`
replaces over-limit destinations with a safe, non-clickable abbreviated
display, marked `[URL truncated]`. Set `footnote_url_policy=full` to retain
complete destinations. Both options are ignored for other `links` modes.

The response includes the requested URL, extracted `text`, `truncated`,
`limiting_factor`, approximate token counts, cache metadata, low-yield
information, and optional provenance. `approx_tokens` is estimated as
`ceil(characters / 4)`, not with a model tokenizer.

### `POST /api/v1/scrape/chunks`

Uses the same fetch, authentication, robots, cache, and extraction pipeline,
then returns retrieval-ready Markdown chunks with semantic section boundaries,
stable chunk metadata, and source provenance for RAG pipelines. The JSON body accepts `url`,
`include_nav`, `include_header`, `include_footer`, and `render_js`.
The `max_tokens` query parameter defaults to 6000 and accepts 100–50,000;
it budgets each chunk. The decoded upstream HTML limit is 4 MiB by default (`MAX_HTML_BYTES`), and the
extracted-text ceiling is 200,000 characters.

### `POST /api/v1/mobile/scrape/text`

Accepts a JSON body containing `url` and optional inclusion flags. Requires a
valid Supabase user bearer token and verified email. Returns the standard
scrape response.

### `POST /api/v1/reader/read` and `POST /api/v1/reader/continue`

The reader fetches one page into a bounded text snapshot and returns pages
using an opaque continuation cursor. Both endpoints require reader
authentication. The initial request accepts `url`, `max_tokens` (1–6000,
default 1000), and inclusion flags. Continuation accepts `cursor` and
`max_tokens`. Snapshots are process-local, expire after 600 seconds, and may
be evicted sooner; they are not shared across workers or instances.

## MCP

### Stateless Streamable HTTP: `POST /mcp`

Send one JSON-RPC 2.0 message per `application/json` POST. The server returns a
single JSON response; it does not create resumable sessions or push SSE
messages.

These methods are public discovery/liveness operations:

- `initialize`
- `tools/list`
- `ping`

`tools/call` requires the scoped `MCP_API_KEY` or master `API_KEY`.
Discovery advertises exactly `ingest`, `knowledge`, and `assist`. Successful
`ingest` calls return the
extraction envelope in `structuredContent` and as JSON in
`content[0].text`. Tool execution errors are returned in-band with
`isError: true`.

`GET /mcp` returns an immediately closing, empty `text/event-stream`
response. `GET /sse` and `GET /mcp/sse` are compatibility aliases.

The MCP request body is limited to 64 KiB by the application. A deployment
behind a trusted CDN, reverse proxy, or API gateway should enforce the same
limit there as well.

### Legacy MCP helpers

`GET /mcp/tools` advertises the tool schema. `POST /mcp/tools/call` invokes
the tool and requires MCP authentication.

### Tool inputs and budgets

`url` is required. Optional inputs include `mode` (`scrape`, `chunk`, or
`summarize`; `chunked` is an alias), `max_tokens` (default 6000, range
100–50,000), `sections`, `links`, `footnote_url_policy` (`full` or `truncated`,
default `truncated`), `max_footnote_url_length` (positive integer, default 100),
`render_js`, `cache`, and `persist`. The footnote URL options apply only when
`links=footnotes`; truncated destinations are non-clickable abbreviated text.
Token counts are approximate. `summarize` selects leading text; it is not
an AI-generated summary.

`sections` is a newline-separated list of exact heading selectors for scrape
mode. Whitespace and case are normalized for matching; duplicate selectors are
deduplicated, and selected sections are returned in document order. Empty or
whitespace-only selectors, or selectors longer than 200 characters, return
`invalid_arguments`.

### Knowledge and grounded answers

The knowledge workflows use the configured Supabase knowledge core. Mobile
routes require a verified Supabase user bearer token; users can only list,
inspect, refresh, delete, ingest into, and ask questions against their own
documents and authorized public knowledge.

| Method and path | Purpose |
|---|---|
| `POST /api/v1/mobile/rag/ingest` | Fetch a public URL and store a new user-owned knowledge revision |
| `GET /api/v1/mobile/rag/documents?limit=20&offset=0` | List the signed-in user's documents |
| `GET /api/v1/mobile/rag/documents/{document_id}` | Inspect document metadata and bounded chunk previews |
| `POST /api/v1/mobile/rag/documents/{document_id}/refresh` | Re-fetch the owned document URL and create a revision |
| `DELETE /api/v1/mobile/rag/documents/{document_id}` | Delete an owned document |
| `POST /api/v1/mobile/rag/answers` | Return an extractive answer or abstention with chunk-level citations |
| `POST /api/v1/rag/answers` | Answer within the configured non-mobile RAG scope |

Answer requests accept `query`, optional `limit` (1–20), optional
`access_labels`, and optional `document_id`. Responses contain `answer`,
`insufficient_evidence`, `abstention_reason`, and `citations`. Each citation
includes the source URL, final URL when available, heading path, evidence
quote, chunk/revision/document identifiers, and source offsets when available.
The answerer is extractive; it does not generate unsupported multi-hop
reasoning. An empty answer with `insufficient_evidence=true` is an intentional
refusal when retrieved evidence is not adequate.

Responses also include a computed `status` and a `related_passages` list.
`status` is `answered` when an answer was produced, `partial` when the request
abstained but nearby evidence is available, and `insufficient_evidence` when
there is neither an answer nor related evidence. `related_passages` uses the
same citation shape as `citations`, holds at most two passages, and is empty
unless the abstention reason is `below_term_threshold`. Passages are returned
only when they mention the question's named subject, or at least two of its
content terms when no subject is named. For `partial` results `answer` stays
empty and `citations` is empty; clients must present related passages as nearby
evidence, never as an answer. The MCP `ask_knowledge` tool returns the same
`status` and `related_passages` fields.

The document-detail endpoint intentionally returns short previews, not the
whole document. Continue reading by opening its source URL or ask a
document-scoped question using `document_id`; citations link back to the
relevant source.

## Error behavior

REST errors use a JSON `detail` object with a stable `code` and `message`.
MCP tool execution failures set `isError: true`, include a stable error object
at `structuredContent.error` (`code`, `message`, optional `hint`, `retryable`,
and optional `retry_with`), and render the same code and message in
`content[0].text`.

| Condition | REST result | MCP tool error code |
|---|---|---|
| Invalid or unsafe target URL | HTTP 400, `invalid_or_unsafe_url` | `invalid_or_unsafe_url` |
| Robots disallow or robots unavailable | HTTP 403, `blocked_by_robots` or `robots_unreachable` | `upstream_access_denied` or `upstream_connection_error` |
| Caller burst limit | HTTP 429, `burst_rate_limit_exceeded` | `upstream_rate_limited` |
| Upstream returns HTTP 429 | HTTP 502, `upstream_rate_limited` | `upstream_rate_limited` |
| Upstream returns HTTP 401, 402, or 403 | HTTP 502, `upstream_access_denied` | `upstream_access_denied` |
| Other upstream HTTP error | HTTP 502, `upstream_http_error` | `upstream_http_error` |
| Upstream body exceeds the limit (4 MiB default) | HTTP 413, `payload_too_large` | `payload_too_large` |
| Unsupported response media type | HTTP 415, `unsupported_media_type` | `unsupported_media_type` |
| Invalid tool arguments | Not applicable | `invalid_arguments` |
| Unsupported content encoding | HTTP 415, `unsupported_content_encoding` | `unsupported_content_encoding` |
| Too many redirects | HTTP 502, `too_many_redirects` | `too_many_redirects` |
| Upstream timeout or connection failure | HTTP 504 or 502 | `upstream_timeout` or `upstream_connection_error` |
| JavaScript rendering failure or disabled feature | HTTP 400 or 502 | `render_js_disabled` or `upstream_render_error` |
| Request body exceeds MCP limit | HTTP 413, JSON-RPC `-32600` | Not applicable |

## Service limits

| Limit | Value |
|---|---:|
| Decoded upstream HTML | 4 MiB (default) |
| Redirects | 5 |
| Default scrape/MCP token budget | 6000 |
| Scrape/MCP token budget range | 100–50,000 |
| Extracted-text ceiling for chunk/MCP modes | 200,000 characters |
| MCP JSON-RPC request body | 64 KiB |
| Default burst limit | 60 requests per 60 seconds |
| Default process-local cache TTL | 86400 seconds (24 h) |
| JavaScript rendering | Disabled unless enabled by the operator |

`X-Request-ID` is returned for request correlation. Share it when reporting
an issue; do not share API keys, bearer tokens, continuation cursors, or
private page content.
