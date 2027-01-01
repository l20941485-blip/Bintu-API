"""Assist routes natural language to the right tool without crossing safety lines."""

import asyncio

import pytest

from bintu.mcp import assistant

DOC_A = "11111111-1111-4111-8111-111111111111"
DOC_B = "22222222-2222-4222-8222-222222222222"
DOCS = [
    {"document_id": DOC_A, "title": "Alpha Guide", "canonical_url": "https://a.example/x", "updated_at": "2026-01-01"},
    {"document_id": DOC_B, "title": "Beta Notes", "canonical_url": "https://b.example/y", "updated_at": "2026-06-01"},
]


def run_assist(monkeypatch, message, responder):
    calls = []

    async def fake(request, settings, request_id, params):
        args = params["arguments"]
        calls.append(args)
        return responder(args)

    monkeypatch.setattr(assistant, "call_assistant_tool", fake)
    result = asyncio.run(
        assistant.call_chat_tool(None, None, "r1", {"arguments": {"message": message}})
    )
    return result, calls


def default_responder(args):
    if args.get("operation") == "list":
        return assistant._tool_result({"documents": DOCS, "total": 2})
    if args.get("domain") == "extraction":
        return assistant._tool_result(
            {"content_cleaning": {"extractive_summary": {"sentences": [{"text": "One."}, {"text": "Two."}]}}}
        )
    return assistant._tool_result({"status": "ok"})


@pytest.mark.parametrize(
    ("text", "url", "expected"),
    [
        ("summarize https://example.com", "https://example.com", "summarize"),
        ("add https://example.com to my knowledge base", "https://example.com", "add_to_knowledge"),
        ("list my documents", None, "list_documents"),
        ("delete document now", None, "delete_document"),
        ("update me on the news", None, "unknown"),
        ("hello", None, "unknown"),
    ],
)
def test_classification(text, url, expected):
    assert assistant._classify_intent(text.lower(), url) == expected


def test_summarize_url_is_stateless(monkeypatch):
    result, calls = run_assist(monkeypatch, "summarize https://example.com", default_responder)
    assert [c["domain"] for c in calls] == ["extraction"]
    assert calls[0]["summary_mode"] == "key_sentences"
    meta = result["structuredContent"]["assist"]
    assert meta["intent"] == "summarize_url" and meta["status"] == "ok"
    assert result["structuredContent"]["summary_text"] == "One.\n\nTwo."


def test_delete_requires_explicit_id_and_confirm(monkeypatch):
    result, calls = run_assist(monkeypatch, f"delete document {DOC_A}", default_responder)
    assert all(c.get("operation") != "delete" for c in calls)
    assert result["structuredContent"]["assist"]["status"] == "needs_confirmation"

    result, calls = run_assist(monkeypatch, "delete the Alpha Guide document and confirm", default_responder)
    assert all(c.get("operation") != "delete" for c in calls)
    assert result["structuredContent"]["assist"]["status"] == "needs_confirmation"


def test_confirmed_delete_sets_confirm(monkeypatch):
    _, calls = run_assist(monkeypatch, f"Delete document {DOC_A} and confirm", default_responder)
    deletes = [c for c in calls if c.get("operation") == "delete"]
    assert len(deletes) == 1 and deletes[0]["confirm"] is True


def test_latest_document_is_resolved(monkeypatch):
    _, calls = run_assist(monkeypatch, "ask my latest document what the main point is", default_responder)
    ask = next(c for c in calls if c.get("action") == "ask_knowledge")
    assert ask["document_id"] == DOC_B and ask["mode"] == "question"


def test_ambiguous_document_asks_which(monkeypatch):
    result, calls = run_assist(monkeypatch, "summarize my document", default_responder)
    assert all(c.get("action") != "ask_knowledge" for c in calls)
    assert result["structuredContent"]["assist"]["status"] == "needs_clarification"


def test_listing_error_is_propagated(monkeypatch):
    def failing(args):
        return assistant._tool_error("invalid_session", "A valid sign-in session is required.")

    result, _calls = run_assist(monkeypatch, "inspect my document", failing)
    assert result["isError"] is True
    assert result["structuredContent"]["assist"]["status"] == "error"


def test_unknown_runs_no_tool(monkeypatch):
    result, calls = run_assist(monkeypatch, "hello there", default_responder)
    assert calls == []
    assert result["structuredContent"]["assist"]["intent"] == "unknown"
