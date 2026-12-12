"""Anonymous docs answers are audited without storing the caller identity."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from bintu.access.docs import docs_access_context
from bintu.audit.hooks import pseudonymize, record_public_answer_audit
from bintu.audit.models import AuditEvent
from bintu.audit.service import AuditService

RAW_IDENTITY = "203.0.113.77"


class MemoryRepo:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def persist(self, event: AuditEvent) -> None:
        self.events.append(event)


def _answer(abstain: bool = False) -> SimpleNamespace:
    citation = SimpleNamespace(
        chunk_id="ch1", revision_id="rev1", document_id="doc1", quote="SECRET QUOTE"
    )
    return SimpleNamespace(
        answer="SECRET ANSWER",
        citations=() if abstain else (citation,),
        retrieved_chunks=(1, 2),
        insufficient_evidence=abstain,
        abstention_reason="no_relevant_evidence" if abstain else None,
    )


def test_pseudonym_hides_identity_and_is_stable_per_key() -> None:
    token = pseudonymize(RAW_IDENTITY, key=b"k1")
    assert RAW_IDENTITY not in token and token.startswith("anon:")
    assert token == pseudonymize(RAW_IDENTITY, key=b"k1")
    assert token != pseudonymize(RAW_IDENTITY, key=b"k2")
    assert token != pseudonymize("203.0.113.78", key=b"k1")


def test_public_answer_event_shape() -> None:
    repo = MemoryRepo()
    actor = pseudonymize(RAW_IDENTITY, key=b"k1")
    asyncio.run(
        AuditService(repo).record_public_answer(
            actor, docs_access_context(), _answer(), action="docs.answer"
        )
    )
    event = repo.events[0]
    assert event.actor_type == "anonymous" and event.actor_user_id == actor
    assert event.action == "docs.answer" and event.reason == "answered"
    assert event.organization_id is None
    assert event.detail["chunk_ids"] == ["ch1"]
    assert event.detail["labels"] == ["docs"]
    assert "SECRET" not in repr(event) and RAW_IDENTITY not in repr(event)


def test_public_abstention_records_reason() -> None:
    repo = MemoryRepo()
    asyncio.run(
        AuditService(repo).record_public_answer(
            "anon:x", docs_access_context(), _answer(abstain=True), action="docs.answer"
        )
    )
    assert repo.events[0].reason == "no_relevant_evidence"
    assert repo.events[0].detail["abstained"] is True


def test_hook_is_noop_without_client() -> None:
    asyncio.run(
        record_public_answer_audit(
            None, RAW_IDENTITY, docs_access_context(), _answer(), action="docs.answer"
        )
    )
