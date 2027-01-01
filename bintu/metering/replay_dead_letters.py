"""Replay stored usage dead letters. Safe to rerun: idempotency keys dedupe."""

from __future__ import annotations

import argparse
import asyncio
import logging
from datetime import datetime

from bintu.integrations.supabase import execute_supabase_rpc
from bintu.metering.models import UsageEvent
from bintu.metering.service import record_usage_event

logger = logging.getLogger("bintu.metering")


def _event_from_row(row: dict) -> UsageEvent:
    organization_id = row.get("organization_id")
    return UsageEvent(
        identity=str(row["identity"]),
        source=row["source"],
        feature=row["feature"],
        quantity=int(row["quantity"]),
        occurred_at=datetime.fromisoformat(row["occurred_at"]),
        organization_id=str(organization_id) if organization_id else None,
        idempotency_key=row["idempotency_key"],
    )


async def _mark(supabase, row_id: str, replayed: bool, error_type: str | None) -> None:
    try:
        await execute_supabase_rpc(
            supabase,
            "mark_usage_dead_letter",
            {"p_id": row_id, "p_replayed": replayed, "p_error": error_type},
        )
    except Exception as error:
        logger.warning("usage_dead_letter_mark_failed error_type=%s", type(error).__name__)


async def replay_dead_letters(supabase, *, limit: int = 100) -> dict[str, int]:
    response = await execute_supabase_rpc(supabase, "list_usage_dead_letters", {"p_limit": limit})
    rows = response.data or []
    replayed = 0
    failed = 0
    for row in rows:
        try:
            await record_usage_event(supabase, _event_from_row(row))
        except Exception as error:
            failed += 1
            await _mark(supabase, row["id"], False, type(error).__name__)
            continue
        replayed += 1
        await _mark(supabase, row["id"], True, None)
    return {"found": len(rows), "replayed": replayed, "failed": failed}


async def _main(limit: int) -> dict[str, int]:
    from bintu.integrations.supabase import create_supabase_client
    from bintu.settings import Settings
    from bintu.storage.postgres import PostgresClient

    client = await create_supabase_client(Settings.from_env())
    if client is None:
        raise RuntimeError(
            "Set BINTU_DATABASE_URL, or SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY."
        )
    try:
        return await replay_dead_letters(client, limit=limit)
    finally:
        if isinstance(client, PostgresClient):
            await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    print(asyncio.run(_main(args.limit)))


if __name__ == "__main__":
    main()
