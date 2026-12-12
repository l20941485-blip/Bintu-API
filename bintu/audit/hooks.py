"""Thin helpers that connect routes to the audit service."""

from __future__ import annotations

from typing import Any

from bintu.audit.service import AuditService
from bintu.audit.supabase import SupabaseAuditRepository


async def record_answer_audit(
    client: Any,
    principal: Any,
    access_context: Any,
    answer: Any,
) -> None:
    if client is None:
        return
    await AuditService(SupabaseAuditRepository(client)).record_answer(
        principal, access_context, answer
    )
