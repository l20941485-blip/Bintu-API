"""Tests for the standard MCP Streamable HTTP endpoint (POST /mcp)."""

import json
import unittest
from unittest import mock
from unittest.mock import patch

from fastapi.testclient import TestClient

from bintu.extraction.cache_store import CachedMarkdown
from bintu.mcp import (
    TOOL_ANNOTATIONS,
    TOOL_INPUT_SCHEMA,
    TOOL_NAME,
    TOOL_OUTPUT_SCHEMA,
)
from bintu.scraper.fetcher import FetchedHTML
from bintu.scraper.robots import RobotsDecision
from bintu.settings import Settings
from main import create_app

_robots_patch = mock.patch(
    "bintu.api.scrape_adapter.robots_decision",
    return_value=RobotsDecision(allowed=True, reason="disabled in tests", checked=False),
)


def setUpModule():
    _robots_patch.start()


def tearDownModule():
    _robots_patch.stop()


class McpStreamableTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(Settings(api_key="", rapidapi_proxy_secret=""))
        self.client = TestClient(self.app)

    def rpc(self, method: str, params: dict | None = None, request_id: int = 1):
        return self.client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": request_id,
                "method": method,
                "params": params or {},
            },
        )

    def test_initialize_returns_supported_protocol_and_server_info(self) -> None:
        response = self.rpc("initialize", {"protocolVersion": "2025-11-25"})

        self.assertEqual(response.status_code, 200)
        result = response.json()["result"]
        self.assertEqual(result["protocolVersion"], "2025-11-25")
        self.assertIn("tools", result["capabilities"])
        self.assertEqual(result["serverInfo"]["name"], "bintu")
        # Read the version from the app's own settings instead of hard-coding a
        # literal: the MCP server advertises settings.service_version, so a
        # release bump must not require a second edit in this test.
        self.assertEqual(result["serverInfo"]["version"], self.app.state.settings.service_version)

    def test_initialize_accepts_older_supported_versions(self) -> None:
        response = self.rpc("initialize", {"protocolVersion": "2025-06-18"})

        self.assertEqual(response.json()["result"]["protocolVersion"], "2025-06-18")

    def test_initialize_falls_back_to_latest_for_unknown_version(self) -> None:
        response = self.rpc("initialize", {"protocolVersion": "1999-01-01"})

        self.assertEqual(response.json()["result"]["protocolVersion"], "2025-11-25")

    def test_post_rejects_non_json_accept_header(self) -> None:
        """Transport spec: the client must accept application/json; an SSE-only
        client cannot be served a single-JSON response and must get 406."""
        response = self.client.post(
            "/mcp",
            headers={"Accept": "text/html", "Content-Type": "application/json"},
            json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        self.assertEqual(response.status_code, 406)
        body = response.json()
        self.assertEqual(body["jsonrpc"], "2.0")
        self.assertIn("error", body)
        self.assertIn("application/json", body["error"]["message"])

    def test_post_accepts_json_and_wildcard_accept_headers(self) -> None:
        for accept in (
            "application/json, text/event-stream",
            "application/json",
            "*/*",
        ):
            with self.subTest(accept=accept):
                response = self.client.post(
                    "/mcp",
                    headers={"Accept": accept, "Content-Type": "application/json"},
                    json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
                )
                self.assertEqual(response.status_code, 200)

    def test_post_missing_accept_header_is_tolerated(self) -> None:
        """Gateway Test buttons omit headers; accept them rather than 406."""
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        )
        self.assertEqual(response.status_code, 200)

    def test_ping_returns_empty_result(self) -> None:
        response = self.rpc("ping")

        self.assertEqual(response.json(), {"jsonrpc": "2.0", "id": 1, "result": {}})

    def test_tools_list_matches_the_legacy_schema(self) -> None:
        response = self.rpc("tools/list")

        tools = response.json()["result"]["tools"]
        self.assertEqual(len(tools), 3)
        self.assertEqual(
            {tool["name"] for tool in tools},
            {TOOL_NAME, "knowledge", "assist"},
        )
        scrape_tool = next(
            tool for tool in tools if tool["name"] == TOOL_NAME
        )
        self.assertEqual(scrape_tool["inputSchema"], TOOL_INPUT_SCHEMA)
        self.assertEqual(scrape_tool["outputSchema"], TOOL_OUTPUT_SCHEMA)
        self.assertEqual(scrape_tool["annotations"], TOOL_ANNOTATIONS)
        self.assertTrue(tools[0]["annotations"]["readOnlyHint"])
        self.assertTrue(tools[0]["description"])
        self.assertIn("url", tools[0]["inputSchema"]["properties"])

    def test_tools_call_selects_multiple_sections(self) -> None:
        cached = CachedMarkdown(
            markdown="# Alpha\nAlpha body\n\n# Beta\nBeta body",
            truncated=False,
            html_tokens=100,
            tokens_saved_estimate=0,
            limiting_factor="none",
            extracted_at="2026-01-01T00:00:00+00:00",
        )

        with patch(
            "bintu.api.scrape_adapter._fetch_and_extract",
            new=mock.AsyncMock(return_value=(None, cached, "none", False)),
        ):
            response = self.rpc(
                "tools/call",
                {
                    "name": TOOL_NAME,
                    "arguments": {
                        "url": "https://example.com",
                        "sections": "Alpha\nBeta",
                    },
                },
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["result"]
        self.assertFalse(payload["isError"])

        data = json.loads(payload["content"][0]["text"])
        self.assertEqual(
            [section["heading"] for section in data["selected_sections"]],
            ["Alpha", "Beta"],
        )
        self.assertEqual(
            data["text"],
            "# Alpha\nAlpha body\n\n# Beta\nBeta body",
        )

    def test_tools_call_rejects_whitespace_only_sections(self) -> None:
        response = self.rpc(
            "tools/call",
            {
                "name": TOOL_NAME,
                "arguments": {
                    "url": "https://example.com",
                    "sections": "   \n\n   ",
                },
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["result"]
        self.assertTrue(payload["isError"])
        self.assertEqual(
            payload["structuredContent"]["error"]["code"],
            "invalid_arguments",
        )

    def test_tools_call_rejects_overlong_section_selector(self) -> None:
        response = self.rpc(
            "tools/call",
            {
                "name": TOOL_NAME,
                "arguments": {
                    "url": "https://example.com",
                    "sections": "A" * 201,
                },
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["result"]
        self.assertTrue(payload["isError"])
        self.assertEqual(
            payload["structuredContent"]["error"]["code"],
            "invalid_arguments",
        )

    def test_notification_returns_202_with_empty_body(self) -> None:
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.content, b"")

    def test_tools_call_returns_text_content(self) -> None:
        with patch(
            "bintu.api.scrape_adapter.fetch_html_document",
            return_value=FetchedHTML(body=b"<main>MCP stream</main>", charset=None),
        ):
            response = self.rpc(
                "tools/call",
                {"name": TOOL_NAME, "arguments": {"url": "https://example.com"}},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["result"]
        envelope = json.loads(payload["content"][0]["text"])
        self.assertEqual(envelope["mode"], "scrape")
        self.assertGreater(envelope["tokens"], 0)
        self.assertEqual(envelope["text"], "MCP stream")
        self.assertFalse(payload["isError"])

    def test_tools_call_chunk_mode_returns_structured_json(self) -> None:
        long_text = "Sentence one. " * 200
        with patch(
            "bintu.api.scrape_adapter.fetch_html_document",
            return_value=FetchedHTML(body=f"<main>{long_text}</main>".encode(), charset=None),
        ):
            response = self.rpc(
                "tools/call",
                {
                    "name": TOOL_NAME,
                    "arguments": {
                        "url": "https://example.com",
                        "mode": "chunk",
                        "max_tokens": 100,
                    },
                },
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["result"]
        self.assertFalse(payload["isError"])
        data = json.loads(payload["content"][0]["text"])
        self.assertEqual(data["mode"], "chunk")
        self.assertGreater(data["tokens"], 0)
        self.assertTrue(all("text" in c and "tokens" in c for c in data["chunks"]))
        self.assertTrue(all(c["tokens"] <= 100 for c in data["chunks"]))

    def test_tools_call_summarize_mode_truncates_to_budget(self) -> None:
        long_text = "Sentence one. " * 100
        with patch(
            "bintu.api.scrape_adapter.fetch_html_document",
            return_value=FetchedHTML(body=f"<main>{long_text}</main>".encode(), charset=None),
        ):
            response = self.rpc(
                "tools/call",
                {
                    "name": TOOL_NAME,
                    "arguments": {
                        "url": "https://example.com",
                        "mode": "summarize",
                        "max_tokens": 100,
                    },
                },
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["result"]
        self.assertFalse(payload["isError"])
        data = json.loads(payload["content"][0]["text"])
        self.assertEqual(data["mode"], "summarize")
        self.assertLessEqual(data["tokens"], 100)

    def test_tools_call_render_js_disabled_is_in_band_tool_error(self) -> None:
        response = self.rpc(
            "tools/call",
            {
                "name": TOOL_NAME,
                "arguments": {"url": "https://example.com", "render_js": True},
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["result"]
        self.assertTrue(payload["isError"])
        self.assertIn("render_js_disabled", payload["content"][0]["text"])

    def test_tools_call_rejects_invalid_mode(self) -> None:
        """Invalid mode strings use the stable tool argument error contract."""
        response = self.rpc(
            "tools/call",
            {
                "name": TOOL_NAME,
                "arguments": {"url": "https://example.com", "mode": "not-a-mode"},
            },
        )

        error = response.json()["result"]["structuredContent"]["error"]
        self.assertEqual(error["code"], "invalid_arguments")

    def test_tools_call_rejects_invalid_mode_case_variants(self) -> None:
        """Case/whitespace variants of unknown modes use invalid_arguments."""
        for bad_mode in ("INVALID", "chunked!"):
            with self.subTest(mode=bad_mode):
                response = self.rpc(
                    "tools/call",
                    {
                        "name": TOOL_NAME,
                        "arguments": {"url": "https://example.com", "mode": bad_mode},
                    },
                )
                error = response.json()["result"]["structuredContent"]["error"]
                self.assertEqual(error["code"], "invalid_arguments")

    def test_tools_call_accepts_whitespace_tolerant_valid_modes(self) -> None:
        """Whitespace/case-tolerant normalization of valid modes succeeds."""
        for mode in (" Scrape ", "CHUNK", "Summarize"):
            with self.subTest(mode=mode):
                with patch(
                    "bintu.api.scrape_adapter.fetch_html_document",
                    return_value=FetchedHTML(body=b"<main>ok</main>", charset=None),
                ):
                    response = self.rpc(
                        "tools/call",
                        {
                            "name": TOOL_NAME,
                            "arguments": {"url": "https://example.com", "mode": mode},
                        },
                    )
                self.assertEqual(response.status_code, 200)
                payload = response.json()["result"]
                self.assertFalse(payload["isError"])

    def test_tools_call_accepts_valid_modes(self) -> None:
        """All three canonical modes pass validation on the streamable endpoint."""
        for mode in ("scrape", "chunk", "summarize"):
            with self.subTest(mode=mode):
                with patch(
                    "bintu.api.scrape_adapter.fetch_html_document",
                    return_value=FetchedHTML(body=b"<main>ok</main>", charset=None),
                ):
                    response = self.rpc(
                        "tools/call",
                        {
                            "name": TOOL_NAME,
                            "arguments": {"url": "https://example.com", "mode": mode},
                        },
                    )
                self.assertEqual(response.status_code, 200)
                payload = response.json()["result"]
                self.assertFalse(payload["isError"])

    def test_tools_call_unknown_tool_is_invalid_params(self) -> None:
        response = self.rpc("tools/call", {"name": "other", "arguments": {"url": "https://example.com"}})

        error = response.json()["error"]
        self.assertEqual(error["code"], -32602)

    def test_legacy_public_tool_names_are_unknown(self) -> None:
        for name in ("bintu_scrape_text", "bintu_assistant", "bintu_chat"):
            with self.subTest(name=name):
                response = self.rpc(
                    "tools/call",
                    {"name": name, "arguments": {}},
                )
                error = response.json()["error"]
                self.assertEqual(error["code"], -32602)
                self.assertEqual(error["message"], f"Unknown tool: {name}")

    def test_tools_call_missing_url_is_invalid_params(self) -> None:
        response = self.rpc("tools/call", {"name": TOOL_NAME, "arguments": {}})

        result = response.json()["result"]
        self.assertTrue(result["isError"])
        self.assertEqual(
            result["structuredContent"]["error"]["code"],
            "invalid_arguments",
        )
        self.assertIn("url", result["structuredContent"]["error"]["message"])

    def test_unsafe_url_is_in_band_tool_error(self) -> None:
        response = self.rpc("tools/call", {"name": TOOL_NAME, "arguments": {"url": "nota-url"}})

        payload = response.json()["result"]
        self.assertTrue(payload["isError"])
        self.assertIn("invalid_or_unsafe_url", payload["content"][0]["text"])

    def test_unknown_method_is_method_not_found(self) -> None:
        response = self.rpc("resources/list")

        self.assertEqual(response.json()["error"]["code"], -32601)

    def test_malformed_json_is_parse_error(self) -> None:
        response = self.client.post(
            "/mcp",
            content="{not json",
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["error"]["code"], -32700)
        self.assertIsNone(payload["id"])

    def test_non_jsonrpc_payload_is_invalid_request(self) -> None:
        response = self.client.post("/mcp", json={"hello": "world"})

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["error"]["code"], -32600)

    def test_wrong_content_type_is_invalid_request(self) -> None:
        response = self.client.post(
            "/mcp",
            content=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}),
            headers={"Content-Type": "text/plain"},
        )

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["error"]["code"], -32600)
        self.assertIsNone(payload["id"])

    def test_array_payload_is_invalid_request(self) -> None:
        response = self.client.post(
            "/mcp",
            content=json.dumps([{"jsonrpc": "2.0", "id": 1, "method": "ping"}]),
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], -32600)

    def test_discovery_methods_pass_without_key_when_configured(self) -> None:
        # initialize/tools/list/ping are the tokenless onboarding surface:
        # health checkers and Claude Web cannot send headers during setup.
        app = create_app(Settings(api_key="owner-key", rapidapi_proxy_secret=""))
        client = TestClient(app)
        for method, params in (
            ("initialize", {"protocolVersion": "2025-11-25"}),
            ("tools/list", {}),
            ("ping", {}),
        ):
            with self.subTest(method=method):
                response = client.post(
                    "/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": method,
                        "params": params,
                    },
                )

                self.assertEqual(response.status_code, 200)

    def test_tools_call_requires_api_key_when_configured(self) -> None:
        app = create_app(Settings(api_key="owner-key", rapidapi_proxy_secret=""))
        client = TestClient(app)
        call_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": TOOL_NAME, "arguments": {"url": "https://example.com"}},
        }
        unauthorized = client.post("/mcp", json=call_payload)

        self.assertEqual(unauthorized.status_code, 401)
        payload = unauthorized.json()
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["id"], 1)
        self.assertEqual(payload["error"]["code"], -32001)
        self.assertIn("premium subscription", payload["error"]["message"])
        self.assertEqual(payload["error"]["data"]["code"], "premium_required")
        self.assertEqual(payload["error"]["data"]["upgrade_url"], "https://mcpize.com")
        with patch(
            "bintu.api.scrape_adapter.fetch_html_document",
            return_value=FetchedHTML(body=b"<main>gated</main>", charset=None),
        ):
            authorized = client.post("/mcp", json=call_payload, headers={"X-API-Key": "owner-key"})
        self.assertEqual(authorized.status_code, 200)
        envelope = json.loads(authorized.json()["result"]["content"][0]["text"])
        self.assertEqual(envelope["text"], "gated")
        self.assertIn("tokens", envelope)

    def test_initialize_is_public_so_gateway_probes_pass_without_key(self) -> None:
        app = create_app(Settings(api_key="owner-key", rapidapi_proxy_secret=""))
        client = TestClient(app)
        response = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-11-25"},
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["result"]["serverInfo"]["name"], "bintu")

    def test_execution_accepts_authorization_bearer_with_either_key(self) -> None:
        app = create_app(Settings(api_key="owner-key", rapidapi_proxy_secret="", mcp_api_key="claude-key"))
        client = TestClient(app)
        call_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": TOOL_NAME, "arguments": {"url": "https://example.com"}},
        }
        with patch(
            "bintu.api.scrape_adapter.fetch_html_document",
            return_value=FetchedHTML(body=b"<main>bearer ok</main>", charset=None),
        ):
            for token in ("owner-key", "claude-key"):
                with self.subTest(token=token):
                    response = client.post(
                        "/mcp",
                        json=call_payload,
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    self.assertEqual(response.status_code, 200)
                    envelope = json.loads(response.json()["result"]["content"][0]["text"])
                    self.assertEqual(envelope["text"], "bearer ok")
                    self.assertIn("tokens", envelope)

    def test_execution_rejects_invalid_bearer_with_premium_detail(self) -> None:
        app = create_app(Settings(api_key="owner-key", rapidapi_proxy_secret="", mcp_api_key="claude-key"))
        client = TestClient(app)
        response = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": TOOL_NAME,
                    "arguments": {"url": "https://example.com"},
                },
            },
            headers={"Authorization": "Bearer wrong-token"},
        )

        self.assertEqual(response.status_code, 401)
        payload = response.json()
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["error"]["code"], -32001)
        self.assertEqual(payload["error"]["data"]["code"], "premium_required")
        self.assertEqual(payload["error"]["data"]["upgrade_url"], "https://mcpize.com")
        self.assertIn(
            "premium subscription",
            payload["error"]["message"],
        )

    def test_get_returns_empty_sse_stream_for_stateless_server(self) -> None:
        response = self.client.get("/mcp")

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers["content-type"])

    def test_sse_alias_paths_return_same_empty_stream(self) -> None:
        for path in ("/sse", "/mcp/sse"):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                self.assertIn("text/event-stream", response.headers["content-type"])

    def test_delete_and_unknown_methods_are_method_not_allowed(self) -> None:
        for method in ("DELETE", "PUT", "PATCH"):
            with self.subTest(method=method):
                response = self.client.request(method, "/mcp")
                self.assertEqual(response.status_code, 405)
                self.assertIn("POST", response.headers["allow"])

    def test_unsupported_protocol_version_is_rejected_with_400(self) -> None:
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
            headers={"MCP-Protocol-Version": "1999-01-01"},
        )

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["id"], 1)
        self.assertEqual(payload["error"]["code"], -32602)
        self.assertIn("1999-01-01", payload["error"]["message"])
        self.assertIn("2025-11-25", payload["error"]["data"]["supported"])

    def test_supported_protocol_version_header_is_accepted(self) -> None:
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
            headers={"MCP-Protocol-Version": "2025-11-25"},
        )

        self.assertEqual(response.json(), {"jsonrpc": "2.0", "id": 1, "result": {}})

    def test_missing_protocol_version_falls_back_per_spec(self) -> None:
        response = self.rpc("ping")

        self.assertEqual(response.json(), {"jsonrpc": "2.0", "id": 1, "result": {}})

    def test_foreign_origin_is_rejected_with_403(self) -> None:
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
            headers={"Origin": "https://evil.example"},
        )

        self.assertEqual(response.status_code, 403)

    def test_legacy_helpers_still_work_alongside(self) -> None:
        response = self.client.get("/mcp/tools")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {tool["name"] for tool in response.json()["tools"]},
            {TOOL_NAME, "knowledge", "assist"},
        )


    def test_tools_call_applies_chunk_token_budget_alias_and_max_tokens_precedence(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        seen_budgets: list[int] = []

        async def _fake_fetch(_request, _url, **kwargs):
            seen_budgets.append(kwargs["max_tokens"])
            doc = SimpleNamespace(
                text="Hello world. Second sentence here.",
                title="Sample",
                final_url="https://example.com",
                content_cleaning=SimpleNamespace(applied=False, strategy="none", terminal_sections_removed=0),
                content_quality=None,
                deduplicated_count=0,
            )
            cached = SimpleNamespace(
                markdown="Hello world. Second sentence here.",
                truncated=False,
                extracted_at="2026-01-01T00:00:00Z",
                content_cleaning={"applied": False, "strategy": "standard"},
            )
            return doc, cached, "none", False

        with patch(
            "bintu.mcp.streamable.routes_common_fetch_and_extract",
            new=AsyncMock(side_effect=_fake_fetch),
        ):
            alias_only = self.rpc(
                "tools/call",
                {
                    "name": TOOL_NAME,
                    "arguments": {
                        "url": "https://example.com",
                        "chunk_token_budget": 250,
                    },
                },
                request_id=10,
            )
            self.assertEqual(alias_only.status_code, 200)
            self.assertEqual(seen_budgets[-1], 250)

            conflict = self.rpc(
                "tools/call",
                {
                    "name": TOOL_NAME,
                    "arguments": {
                        "url": "https://example.com",
                        "chunk_token_budget": 250,
                        "max_tokens": 400,
                    },
                },
                request_id=11,
            )
            self.assertEqual(conflict.status_code, 200)
            self.assertEqual(seen_budgets[-1], 400)

    def test_tools_call_rejects_out_of_range_max_tokens_and_overlap_tokens(self) -> None:
        for bad_args in (
            {"url": "https://example.com", "max_tokens": 50},
            {"url": "https://example.com", "max_tokens": 60000},
            {"url": "https://example.com", "max_tokens": 500, "overlap_tokens": -1},
            {"url": "https://example.com", "max_tokens": 500, "overlap_tokens": 500},
        ):
            response = self.rpc(
                "tools/call",
                {"name": TOOL_NAME, "arguments": bad_args},
                request_id=20,
            )
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            result = payload["result"]
            self.assertTrue(result["isError"])
            self.assertIn("invalid_arguments:", result["content"][0]["text"])


    def test_tools_call_maps_fetch_exceptions_and_run_extraction_http_exception(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        from fastapi import HTTPException

        from bintu.mcp import streamable as streamable_module

        for exc in (
            streamable_module.mcp_adapter.PayloadTooLarge("too large"),
            TimeoutError("timed out"),
        ):
            with patch(
                "bintu.mcp.streamable.routes_common_fetch_and_extract",
                new=AsyncMock(side_effect=exc),
            ):
                resp = self.rpc(
                    "tools/call",
                    {"name": TOOL_NAME, "arguments": {"url": "https://example.com"}},
                    request_id=30,
                )
            self.assertEqual(resp.status_code, 200)
            result = resp.json()["result"]
            self.assertTrue(result["isError"])

        async def _fake_fetch(_request, _url, **_kwargs):
            doc = SimpleNamespace(
                text="Hello world.",
                title="Sample",
                final_url="https://example.com",
                content_cleaning={"applied": False, "strategy": "standard"},
                content_quality=None,
                deduplicated_count=0,
            )
            cached = SimpleNamespace(
                markdown="Hello world.",
                truncated=False,
                extracted_at="2026-01-01T00:00:00Z",
                content_cleaning={"applied": False, "strategy": "standard"},
            )
            return doc, cached, "none", False

        with (
            patch(
                "bintu.mcp.streamable.routes_common_fetch_and_extract",
                new=AsyncMock(side_effect=_fake_fetch),
            ),
            patch.object(
                streamable_module.mcp_adapter,
                "decode_source_text",
                return_value="<html><body>Hello world.</body></html>",
            ),
            patch.object(
                streamable_module.mcp_adapter,
                "build_cache_economics",
                return_value={},
            ),
            patch.object(
                streamable_module.mcp_adapter,
                "run_extraction",
                new=AsyncMock(side_effect=HTTPException(status_code=503, detail="Extractor busy")),
            ),
        ):
            http_resp = self.rpc(
                "tools/call",
                {"name": TOOL_NAME, "arguments": {"url": "https://example.com"}},
                request_id=31,
            )

        self.assertEqual(http_resp.status_code, 200)
        http_result = http_resp.json()["result"]
        self.assertTrue(http_result["isError"])


class McpScopedApiKeyTests(unittest.TestCase):
    """MCP_API_KEY unlocks the MCP surfaces only, never REST or /metrics."""

    def setUp(self) -> None:
        self.app = create_app(Settings(api_key="owner-key", rapidapi_proxy_secret="", mcp_api_key="claude-key"))
        self.client = TestClient(self.app)

    def rpc(self, method: str, params: dict | None = None, headers: dict | None = None):
        return self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
            headers=headers or {},
        )

    def test_scoped_key_is_accepted_on_streamable_endpoint(self) -> None:
        response = self.rpc("tools/list", headers={"X-API-Key": "claude-key"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {tool["name"] for tool in response.json()["result"]["tools"]},
            {TOOL_NAME, "knowledge", "assist"},
        )

    def test_scoped_key_is_accepted_on_legacy_helpers(self) -> None:
        response = self.client.get("/mcp/tools", headers={"X-API-Key": "claude-key"})

        self.assertEqual(response.status_code, 200)

    def test_scoped_key_is_rejected_on_rest_routes(self) -> None:
        response = self.client.get(
            "/api/v1/scrape/text?url=https://example.com",
            headers={"X-API-Key": "claude-key"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"]["code"], "invalid_api_key")

    def test_scoped_key_is_rejected_on_metrics(self) -> None:
        response = self.client.get("/metrics", headers={"X-API-Key": "claude-key"})

        self.assertEqual(response.status_code, 401)

    def test_master_key_still_works_on_mcp(self) -> None:
        response = self.rpc("tools/list", headers={"X-API-Key": "owner-key"})

        self.assertEqual(response.status_code, 200)

    def test_unknown_key_is_rejected_on_execution(self) -> None:
        # Discovery is public now, so the wrong-key contract lives on tools/call.
        response = self.rpc(
            "tools/call",
            {"name": TOOL_NAME, "arguments": {"url": "https://example.com"}},
            headers={"X-API-Key": "wrong-key"},
        )

        self.assertEqual(response.status_code, 401)
        payload = response.json()
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["error"]["code"], -32001)
        self.assertEqual(payload["error"]["data"]["code"], "premium_required")
        self.assertEqual(payload["error"]["data"]["upgrade_url"], "https://mcpize.com")
        self.assertIn("premium subscription", payload["error"]["message"])

    def test_scoped_key_can_be_the_only_configured_secret(self) -> None:
        app = create_app(Settings(api_key="", rapidapi_proxy_secret="", mcp_api_key="claude-key"))
        client = TestClient(app)

        response = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            headers={"X-API-Key": "claude-key"},
        )

        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
