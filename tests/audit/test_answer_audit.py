"""Answer audit events carry evidence IDs, never text."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from bintu.audit.hooks import record_answer_audit
from bintu.audit.models import AuditEvent
from bintu.audit.service import AuditService
from bintu.identity.models import Principal

ORG = "aaaaaaaa-0000-0000-0000-000000000001"


class MemoryRepo:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def persist(self, event: AuditEvent) -> None:
        self.events.append(event)


def _citation(chunk: str, revision: str, document: str) -> SimpleNamespace:
    return SimpleNamespace(
        chunk_id=chunk, revision_id=revision, document_id=document,
        quote="SECRET QUOTE TEXT",
    )


def _answer(citations=(), insufficient=False, reason=None) -> SimpleNamespace:
    return SimpleNamespace(
        answer="SECRET ANSWER TEXT",
        citations=tuple(citations),
        retrieved_chunks=tuple(range(5)),
        insufficient_evidence=insufficient,
        abstention_reason=reason,
    )


CONTEXT = SimpleNamespace(organization_id=ORG, collection_id="c1")
USER = Principal(user_id="u1", identity_type="user")


def _record(answer, principal=USER) -> AuditEvent:
    repo = MemoryRepo()
    asyncio.run(AuditService(repo).record_answer(principal, CONTEXT, answer))
    return repo.events[0]


def test_answered_event_has_evidence_ids() -> None:
    event = _record(
        _answer([_citation("ch1", "rev1", "doc1"), _citation("ch2", "rev1", "doc1")])
    )
    assert (event.action, event.outcome, event.reason) == ("answer", "allowed", "answered")
    assert event.organization_id == ORG and event.collection_id == "c1"
    assert event.detail["chunk_ids"] == ["ch1", "ch2"]
    assert event.detail["revision_ids"] == ["rev1"]
    assert event.detail["citation_count"] == 2
    assert event.detail["retrieved_count"] == 5


def test_abstention_records_reason() -> None:
    event = _record(_answer(insufficient=True, reason="no_relevant_evidence"))
    assert event.reason == "no_relevant_evidence"
    assert event.detail["abstained"] is True
    assert event.detail["chunk_ids"] == []


def test_event_never_contains_text() -> None:
    event = _record(_answer([_citation("ch1", "rev1", "doc1")]))
    assert "SECRET" not in repr(event)


def test_api_key_identity_is_recorded() -> None:
    key = Principal(
        user_id="u1", identity_type="api_key", scopes=(), api_key_id="key-9"
    )
    event = _record(_answer(), key)
    assert event.actor_type == "api_key" and event.detail["api_key_id"] == "key-9"


def test_malformed_answer_does_not_raise() -> None:
    repo = MemoryRepo()
    asyncio.run(AuditService(repo).record_answer(USER, CONTEXT, object()))
    assert repo.events == []


def test_hook_is_noop_without_client() -> None:
    asyncio.run(record_answer_audit(None, USER, CONTEXT, _answer()))
