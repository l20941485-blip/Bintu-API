import asyncio
from types import SimpleNamespace

from bintu.errors.codes import ERROR_CODES
from bintu.errors.tool_errors import retry_policy_for_code
from bintu.mcp.assistant import call_assistant_tool


def test_knowledge_backend_timeout_is_registered_and_retryable() -> None:
    assert "knowledge_backend_timeout" in ERROR_CODES

    retryable, retry_with = retry_policy_for_code("knowledge_backend_timeout")
    assert retryable is True
    assert retry_with == "retry_after_delay"


def test_assistant_invalid_arguments_use_structured_error() -> None:
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(supabase_client=None))
    )

    result = asyncio.run(
        call_assistant_tool(
            request,
            SimpleNamespace(),
            "req_invalid",
            {"arguments": []},
        )
    )

    assert result["isError"] is True
    error = result["structuredContent"]["error"]
    assert error["code"] == "invalid_arguments"
    assert error["retryable"] is False
    assert error["retry_with"] == "correct_arguments"


def test_assistant_knowledge_core_unavailable_is_structured() -> None:
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(supabase_client=None))
    )

    result = asyncio.run(
        call_assistant_tool(
            request,
            SimpleNamespace(),
            "req_unavailable",
            {
                "arguments": {
                    "domain": "knowledge",
                    "action": "ask_knowledge",
                    "query": "What does this document say?",
                    "document_id": "00000000-0000-4000-8000-000000000123",
                }
            },
        )
    )

    assert result["isError"] is True
    error = result["structuredContent"]["error"]
    assert error["code"] == "knowledge_core_unavailable"
    assert error["retryable"] is False
    assert "domain=extraction" in result["content"][0]["text"]
