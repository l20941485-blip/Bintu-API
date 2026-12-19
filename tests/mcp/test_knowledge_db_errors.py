import asyncio
import json
from unittest.mock import AsyncMock, patch

from postgrest.exceptions import APIError

from bintu.mcp import assistant


def _call(code):
    error = APIError({"message": "boom", "code": code, "details": "", "hint": ""})
    with patch.object(assistant, "_call_assistant_tool_impl", AsyncMock(side_effect=error)):
        return asyncio.run(assistant.call_assistant_tool(None, 1, {}))


def test_invalid_input_syntax_maps_to_invalid_arguments():
    result = _call("22P02")
    assert result["isError"] is True
    assert "invalid_arguments" in json.dumps(result, default=str)


def test_no_rows_maps_to_document_not_found():
    assert "document_not_found" in json.dumps(_call("PGRST116"), default=str)


def test_other_database_errors_map_to_knowledge_core_error():
    result = _call("57014")
    assert result["isError"] is True
    assert "knowledge_core_error" in json.dumps(result, default=str)
