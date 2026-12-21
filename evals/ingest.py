"""Ingest the eval corpus into the Bintu RAG index.

Reads URLs from evals/corpus.json and POSTs each one to
POST /api/v1/mobile/rag/ingest with {"url": ...} and an X-API-Key header.
The API key is read at runtime via getpass and is never written to a file.
Stdlib only.
"""

import getpass
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = os.environ.get("BINTU_BASE_URL", "https://bintu-api.onrender.com")
INGEST_ROUTE = "/api/v1/mobile/rag/ingest"
CORPUS = Path("evals/corpus.json")
TIMEOUT = 120


def ingest(url: str, key: str) -> tuple[int, object]:
    req = urllib.request.Request(
        BASE + INGEST_ROUTE,
        data=json.dumps({"url": url}).encode(),
        headers={"X-API-Key": key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        raw = e.read() or b""
        try:
            body = json.loads(raw)
        except ValueError:
            body = {"detail": raw.decode("utf-8", "replace")[:300] or "<empty body>"}
        return e.code, body


def main() -> int:
    key = "".join(getpass.getpass("API key: ").split())
    urls = json.loads(CORPUS.read_text(encoding="utf-8"))
    failed = 0
    for url in urls:
        status, body = ingest(url, key)
        if 200 <= status < 300:
            print(f"OK {status} {url}")
        else:
            failed += 1
            print(f"ERROR {status} {body} {url}")
    if failed:
        print(f"\n{failed} of {len(urls)} ingestions failed")
        return 1
    print(f"\n{len(urls)} URLs ingested")
    return 0


if __name__ == "__main__":
    sys.exit(main())