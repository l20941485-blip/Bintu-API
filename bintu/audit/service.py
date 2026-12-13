"""Records access decisions and answers without ever failing the request."""

from __future__ import annotations

import logging
from typing import Any, Protocol

from bintu.access.models import AccessDecision
from bintu.audit.models import AuditEvent
from bintu.identity.models import Principal

logger = logging.getLogger(__name__)


class AuditRepository(Protocol):
    async def persist(self, event: AuditEvent) -> None: ...


def _principal_detail(principal: Principal) -> dict[str, Any]:
    detail: dict[str, Any] = {}
    if principal.identity_type == "api_key":
        detail["scopes"] = list(principal.scopes)
        if principal.api_key_id:
            detail["api_key_id"] = principal.api_key_id
        if principal.organization_id:
            detail["bound_organization_id"] = principal.organization_id
    return detail


def _answer_detail(answer: Any) -> tuple[dict[str, Any], str]:
    """Evidence IDs and abstention state only; never question or answer text."""
    citations = tuple(answer.citations)
    detail: dict[str, Any] = {
        "chunk_ids": [c.chunk_id for c in citations],
        "revision_ids": sorted({c.revision_id for c in citations}),
        "document_ids": sorted({c.document_id for c in citations}),
        "citation_count": len(citations),
        "retrieved_count": len(tuple(answer.retrieved_chunks)),
    }
    reason = "answered"
    if answer.insufficient_evidence:
        reason = answer.abstention_reason or "abstained"
        detail["abstained"] = True
    return detail, reason


class AuditService:
    def __init__(self, repository: AuditRepository) -> None:
        self._repository = repository

    async def record_decision(
        self,
        principal: Principal,
        decision: AccessDecision,
        *,
        action: str,
    ) -> None:
        try:
            detail: dict[str, Any] = {}
            if decision.role:
                detail["role"] = decision.role
            detail.update(_principal_detail(principal))
            event = AuditEvent.now(
                actor_user_id=principal.user_id,
                actor_type=principal.identity_type,
                action=action.strip().lower(),
                outcome="allowed" if decision.allowed else "denied",
                reason=decision.reason,
                organization_id=decision.organization_id,
                collection_id=decision.collection_id,
                detail=detail,
            )
            await self._repository.persist(event)
        except Exception:  # audit must never break the request path
            logger.exception("audit event could not be recorded")

    async def record_answer(
        self,
        principal: Principal,
        access_context: Any,
        answer: Any,
    ) -> None:
        try:
            detail = _principal_detail(principal)
            answer_detail, reason = _answer_detail(answer)
            detail.update(answer_detail)
            event = AuditEvent.now(
                actor_user_id=principal.user_id,
                actor_type=principal.identity_type,
                action="answer",
                outcome="allowed",
                reason=reason,
                organization_id=getattr(access_context, "organization_id", None),
                collection_id=getattr(access_context, "collection_id", None),
                resource_type="answer",
                detail=detail,
            )
            await self._repository.persist(event)
        except Exception:  # audit must never break the request path
            logger.exception("answer audit event could not be recorded")

    async def record_public_answer(
        self,
        actor_id: str,
        access_context: Any,
        answer: Any,
        *,
        action: str,
    ) -> None:
        """Audit an unauthenticated answer; actor_id must already be pseudonymous."""
        try:
            detail, reason = _answer_detail(answer)
            detail["labels"] = list(
                getattr(access_context, "permitted_access_labels", ())
            )
            event = AuditEvent.now(
                actor_user_id=actor_id,
                actor_type="service",
                action=action.strip().lower(),
                outcome="allowed",
                reason=reason,
                organization_id=getattr(access_context, "organization_id", None),
                resource_type="answer",
                detail=detail,
            )
            await self._repository.persist(event)
        except Exception:  # audit must never break the request path
            logger.exception("public answer audit event could not be recorded")

    async def record_ingest(
        self,
        principal: Principal,
        access_context: Any,
        *,
        document_id: str,
        revision_id: str,
        detail: dict[str, Any],
    ) -> None:
        """Record an ingestion by IDs and file facts; never names or content."""
        try:
            merged = _principal_detail(principal)
            merged.update(detail)
            merged["revision_id"] = revision_id
            event = AuditEvent.now(
                actor_user_id=principal.user_id,
                actor_type=principal.identity_type,
                action="ingest",
                outcome="allowed",
                reason="ingested",
                organization_id=getattr(access_context, "organization_id", None),
                collection_id=getattr(access_context, "collection_id", None),
                resource_type="document",
                resource_id=document_id,
                detail=merged,
            )
            await self._repository.persist(event)
        except Exception:  # audit must never break the request path
            logger.exception("ingest audit event could not be recorded")

    async def record_service_ingest(
        self,
        access_context: Any,
        *,
        document_id: str,
        revision_id: str,
        detail: dict[str, Any],
    ) -> None:
        """Audit an ingest made with the shared service key; IDs and facts only."""
        try:
            merged = dict(detail)
            merged["revision_id"] = revision_id
            merged["labels"] = list(
                getattr(access_context, "permitted_access_labels", ())
            )
            event = AuditEvent.now(
                actor_user_id=str(access_context.user_id),
                actor_type="service",
                action="ingest",
                outcome="allowed",
                reason="ingested",
                organization_id=getattr(access_context, "organization_id", None),
                collection_id=getattr(access_context, "collection_id", None),
                resource_type="document",
                resource_id=document_id,
                detail=merged,
            )
            await self._repository.persist(event)
        except Exception:  # audit must never break the request path
            logger.exception("service ingest audit event could not be recorded")
