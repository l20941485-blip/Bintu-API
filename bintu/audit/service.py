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
        """Record evidence IDs and abstention state; never question or answer text."""
        try:
            citations = tuple(answer.citations)
            detail = _principal_detail(principal)
            detail.update(
                {
                    "chunk_ids": [c.chunk_id for c in citations],
                    "revision_ids": sorted({c.revision_id for c in citations}),
                    "document_ids": sorted({c.document_id for c in citations}),
                    "citation_count": len(citations),
                    "retrieved_count": len(tuple(answer.retrieved_chunks)),
                }
            )
            abstained = bool(answer.insufficient_evidence)
            reason = "answered"
            if abstained:
                reason = answer.abstention_reason or "abstained"
                detail["abstained"] = True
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
