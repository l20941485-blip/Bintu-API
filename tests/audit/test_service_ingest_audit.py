from __future__ import annotations

import asyncio
from types import SimpleNamespace

from bintu.audit.service import AuditService


class _Repo:
    def __init__(self, *, fail: bool = False) -> None:
        self.events: list[object] = []
        self._fail = fail

    async def persist(self, event: object) -> None:
        if self._fail:
            raise RuntimeError("db down")
        self.events.append(event)


def _context() -> SimpleNamespace:
    return SimpleNamespace(
        user_id="docs-service",
        organization_id=None,
        permitted_access_labels=("docs",),
    )


def test_service_ingest_records_ids_and_facts_only() -> None:
    repo = _Repo()
    asyncio.run(
        AuditService(repo).record_service_ingest(
            _context(),
            document_id="doc-1",
            revision_id="rev-1",
            detail={"source": "url", "route": "docs_ingest", "chunk_count": 3},
        )
    )
    (event,) = repo.events
    assert event.actor_type == "service"
    assert event.actor_user_id == "docs-service"
    assert event.action == "ingest"
    assert event.resource_id == "doc-1"
    assert event.detail["revision_id"] == "rev-1"
    assert event.detail["labels"] == ["docs"]
    assert "url" not in {k for k in event.detail if k != "source"}


def test_service_ingest_swallows_repository_errors() -> None:
    asyncio.run(
        AuditService(_Repo(fail=True)).record_service_ingest(
            _context(), document_id="d", revision_id="r", detail={}
        )
    )
