"""Tests for Control Plane scaffolding metadata."""

from bintu_api.control.registry import get_features, get_tools


def test_document_and_batch_ingestion_are_planned_but_disabled() -> None:
    ingestion = get_features()["ingestion"]

    assert ingestion["document"] == {"enabled": False, "status": "planned"}
    assert ingestion["batch"] == {"enabled": False, "status": "planned"}


def test_ingest_tool_declares_unimplemented_intended_capabilities() -> None:
    ingest = next(
        tool for tool in get_tools()["tools"] if tool["name"] == "ingest"
    )

    assert ingest["implementation_status"] == "planned"
    assert set(ingest["intended_capabilities"]) == {
        "single_url",
        "uploaded_document",
        "batch_urls_and_documents",
    }
