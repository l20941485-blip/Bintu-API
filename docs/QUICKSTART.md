# Bintu developer quickstart

Bintu provides public-web extraction and a citation-backed knowledge core.
This guide covers a direct REST call, Python use, MCP discovery, and the
offline development checks.

## Credentials

Set the deployed base URL and a REST API key in your shell. Keep keys out of
URLs, source control, mobile bundles, and logs.

```bash
export BINTU_BASE_URL="https://bintu-api.onrender.com"
export BINTU_API_KEY="your-rest-api-key"
```

MCP execution may instead use the scoped `MCP_API_KEY`. It does not grant REST
access. MCP discovery (`initialize`, `tools/list`, and `ping`) is public.

## Extract a public page with curl

```bash
curl --fail-with-body --silent --show-error \
  --get "$BINTU_BASE_URL/api/v1/scrape/text" \
  --data-urlencode "url=https://example.com/" \
  --header "X-API-Key: $BINTU_API_KEY"
```

The endpoint accepts public HTTP(S) pages. Private, loopback, link-local,
metadata, credentialed, and unsafe redirect targets remain blocked. See
[API_REFERENCE.md](./API_REFERENCE.md) for limits and error contracts.

## Use the REST API from Python

The example uses only the Python standard library:

```python
import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen

base_url = os.environ.get(
    "BINTU_BASE_URL",
    "https://bintu-api.onrender.com",
).rstrip("/")
query = urlencode({"url": "https://example.com/"})
request = Request(
    f"{base_url}/api/v1/scrape/text?{query}",
    headers={"X-API-Key": os.environ["BINTU_API_KEY"]},
)

with urlopen(request, timeout=30) as response:
    result = json.load(response)

print(result["text"])
print("Approximate tokens:", result["approx_tokens"])
```

## Discover MCP tools

Send a JSON-RPC `tools/list` request to `POST /mcp`. Discovery does not require
a key:

```bash
curl --fail-with-body --silent --show-error \
  "$BINTU_BASE_URL/mcp" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

The registry exposes exactly `ingest`, `knowledge`, and `assist`. Tool calls
require an MCP-scoped or master API key; see [MCP_GUIDE.md](./MCP_GUIDE.md).

## Work on Bintu locally

From the repository root, install the development dependencies and run focused
checks:

```powershell
python -m pip install -r requirements-dev.txt
python -m bintu.control.init
python -m pytest tests/control tests/contract tests/mcp tests/security/test_url_safety_regression.py -q
python -m pytest tests -q
ruff check bintu tests
git diff --check
```

Run the deterministic, network-free RAG quality gate and write its JSON
report:

```powershell
python -m tests.rag.evaluations.rag_evaluation `
  --output tests/rag/evaluations/report.json `
  --check
python -m pytest tests/rag/evaluations -q
```

See [CONTRIBUTING.md](../CONTRIBUTING.md) for local setup and
[MCP_GUIDE.md](./MCP_GUIDE.md) for client configuration and tool contracts.
