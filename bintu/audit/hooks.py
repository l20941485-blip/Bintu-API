"""Thin helpers that connect routes to the audit service."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from typing import Any

from bintu.audit.service import AuditService
from bintu.audit.supabase import SupabaseAuditRepository

_HASH_KEY = (
    os.environ.get("BINTU_AUDIT_HASH_KEY", "").encode("utf-8")
    or secrets.token_bytes(32)
)


def pseudonymize(identity: str, *, key: bytes | None = None) -> str:
    """Keyed one-way token for an anonymous caller; never the raw identity."""
    digest = hmac.new(
        key if key is not None else _HASH_KEY,
        identity.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"anon:{digest[:24]}"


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


async def record_public_answer_audit(
    client: Any,
    identity: str,
    access_context: Any,
    answer: Any,
    *,
    action: str,
) -> None:
    if client is None:
        return
    await AuditService(SupabaseAuditRepository(client)).record_public_answer(
        pseudonymize(str(identity)), access_context, answer, action=action
    )


async def record_ingest_audit(
    client: Any,
    principal: Any,
    access_context: Any,
    *,
    document_id: str,
    revision_id: str,
    detail: dict[str, Any],
) -> None:
    if client is None:
        return
    await AuditService(SupabaseAuditRepository(client)).record_ingest(
        principal,
        access_context,
        document_id=document_id,
        revision_id=revision_id,
        detail=detail,
    )


async def record_service_ingest_audit(
    client: Any,
    access_context: Any,
    *,
    document_id: str,
    revision_id: str,
    detail: dict[str, Any],
) -> None:
    if client is None:
        return
    await AuditService(SupabaseAuditRepository(client)).record_service_ingest(
        access_context,
        document_id=document_id,
        revision_id=revision_id,
        detail=detail,
    )
