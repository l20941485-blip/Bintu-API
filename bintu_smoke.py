#!/usr/bin/env python3
"""Live smoke test for the Bintu MCP + REST endpoints. Standard library only, read-only."""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


def post(url, body, key=None, headers=None):
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
         "MCP-Protocol-Version": "2025-11-25"}
    if key:
        h["X-API-Key"] = key
    h.update(headers or {})
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status, text = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, None, str(e), 0
    ms = (time.perf_counter() - t0) * 1000
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    return status, data, text, ms

def get(url, key=None):
    h = {"X-API-Key": key} if key else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="MCP endpoint, e.g. https://host/mcp")
    ap.add_argument("--api-key-env", default="KEY")
    a = ap.parse_args()
    key = os.environ.get(a.api_key_env)
    origin = "/".join(a.url.split("/")[:3])
    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(("PASS " if ok else "FAIL ") + name + (" - " + detail if detail else ""))

    rpc = lambda m, p=None, k=None, i=1: post(a.url, {"jsonrpc": "2.0", "id": i, "method": m, "params": p or {}}, k)

    s = get(origin + "/healthz")
    check("GET /healthz", s == 200, f"HTTP {s}")

    for pv in ("2025-11-25", "2025-06-18", "2026-07-28"):
        s, d, _, ms = rpc("initialize", {"protocolVersion": pv, "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1"}})
        ok = s == 200 and d and "result" in d
        check(f"initialize {pv}", ok, f"HTTP {s}, negotiated {d['result'].get('protocolVersion') if ok else '-'}, {ms:.0f} ms")

    s, d, _, _ = rpc("tools/list")
    tools = (d or {}).get("result", {}).get("tools", [])
    check("tools/list", s == 200 and bool(tools), ", ".join(t.get("name", "?") for t in tools))
    for t in tools:
        if t.get("inputSchema", {}).get("type") != "object":
            check(f"schema {t.get('name')}", False, "inputSchema.type is not object")

    s, d, _, _ = rpc("tools/call", {"name": "no_such_tool", "arguments": {}}, key)
    check("unknown tool is an error, not 5xx", s < 500 and d and "error" in d, f"HTTP {s}")

    if tools:
        name = tools[0]["name"]
        s, d, _, _ = rpc("tools/call", {"name": name, "arguments": {"url": "https://example.com"}})
        check("tools/call without key rejected", s in (401, 403) or (d and "error" in d), f"HTTP {s}")

    if key and tools:
        for name, args in (("knowledge", {"action": "ask_knowledge", "domain": "knowledge", "document_id": "does-not-exist", "query": "x"}),):
            if any(t["name"] == name for t in tools):
                s, d, _, _ = rpc("tools/call", {"name": name, "arguments": args}, key)
                check("bad document_id handled (no 5xx)", 0 < s < 500, f"HTTP {s}")
        s, d, _, ms = rpc("tools/call", {"name": tools[0]["name"], "arguments": {"url": "https://example.com", "max_tokens": 200}}, key)
        res = (d or {}).get("result", {})
        check("authenticated scrape call", s == 200 and res and not res.get("isError"), f"HTTP {s}, {ms:.0f} ms")
        check("content blocks well-formed", isinstance(res.get("content"), list) and all(b.get("type") for b in res.get("content", [])))
    else:
        print("SKIP authenticated checks (no key in $" + a.api_key_env + ")")

    s, _, _, _ = post(a.url, {"jsonrpc": "2.0", "id": 1, "method": "ping"}, None, {"Origin": "https://evil.example"})
    check("foreign Origin rejected", s == 403, f"HTTP {s}")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)

if __name__ == "__main__":
    main()
