"""Tests for Control Plane scaffolding metadata."""

from bintu.control.registry import get_features, get_tools


def test_document_and_batch_ingestion_are_planned_but_disabled() -> None:
    ingestion = get_features()["ingestion"]

    assert ingestion["document"] == {"enabled": False, "status": "planned"}
    assert ingestion["batch"] == {"enabled": False, "status": "planned"}


def test_ingest_exposes_only_url_ingestion() -> None:
    ingest = next(
        tool for tool in get_tools()["tools"] if tool["name"] == "ingest"
    )

    assert ingest["status"] == "enabled"
    assert ingest["enabled"] is True
    assert ingest["capabilities"] == ["url_ingestion"]
    assert set(ingest["planned_capabilities"]) == {
        "document_upload",
        "batch_ingestion",
    }
