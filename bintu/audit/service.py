"""Records access decisions without ever failing the request."""

from __future__ import annotations

import logging
from typing import Any, Protocol

from bintu.access.models import AccessDecision
from bintu.audit.models import AuditEvent
from bintu.identity.models import Principal

logger = logging.getLogger(__name__)


class AuditRepository(Protocol):
    async def persist(self, event: AuditEvent) -> None: ...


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
            if principal.identity_type == "api_key":
                detail["scopes"] = list(principal.scopes)
                if principal.api_key_id:
                    detail["api_key_id"] = principal.api_key_id
                if principal.organization_id:
                    detail["bound_organization_id"] = principal.organization_id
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
