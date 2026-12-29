"""Runs against a real database. Skipped unless BINTU_TEST_DATABASE_URL is set."""

import asyncio
import os
import uuid

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("psycopg_pool")

URL = os.getenv("BINTU_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="BINTU_TEST_DATABASE_URL not set")


def test_table_and_rpc_round_trip():
    from bintu.storage.postgres import PostgresClient

    suffix = uuid.uuid4().hex[:8]
    table, fn = f"bintu_pg_parity_{suffix}", f"bintu_pg_parity_fn_{suffix}"

    async def run():
        client = PostgresClient(URL, pool_max=2)
        try:
            await client._fetch(
                f"CREATE TABLE public.{table} (id uuid PRIMARY KEY, name text, meta jsonb,"
                f" tags text[], gone timestamptz, created_at timestamptz DEFAULT now())"
            )
            await client._fetch(
                f"CREATE FUNCTION public.{fn}(p_ids uuid[], p_limit int DEFAULT 10)"
                f" RETURNS TABLE(id uuid, name text) LANGUAGE sql AS $$"
                f" SELECT t.id, t.name FROM public.{table} t WHERE t.id = ANY(p_ids) LIMIT p_limit $$"
            )
            a, b = str(uuid.uuid4()), str(uuid.uuid4())
            t = client.table
            ins = await t(table).insert({"id": a, "name": "A", "meta": {"k": [1]}, "tags": ["x"]}).execute()
            assert ins.data[0]["meta"] == {"k": [1]} and ins.data[0]["tags"] == ["x"]
            await t(table).upsert({"id": a, "name": "A2"}, on_conflict="id").execute()
            await t(table).insert({"id": b, "name": "B"}).execute()
            got = await t(table).select("id,name").in_("id", [a, b]).order("name", desc=True).execute()
            assert [r["name"] for r in got.data] == ["B", "A2"]
            one = await t(table).select("id").eq("id", a).is_("gone", "null").maybe_single().execute()
            assert one.data == {"id": a}
            none = await t(table).select("id").eq("id", str(uuid.uuid4())).maybe_single().execute()
            assert none.data is None
            upd = await t(table).update({"gone": "2026-01-01T00:00:00+00:00"}).eq("id", b).execute()
            assert upd.data[0]["gone"].startswith("2026-01-01")
            rpc = await client.rpc(fn, {"p_ids": [a, b]}).execute()
            assert {r["name"] for r in rpc.data} == {"A2", "B"}
            rpc = await client.rpc(fn, {"p_ids": [a, b], "p_limit": 1}).execute()
            assert len(rpc.data) == 1
            dele = await t(table).delete().eq("id", a).execute()
            assert len(dele.data) == 1
        finally:
            await client._fetch(f"DROP FUNCTION IF EXISTS public.{fn}(uuid[], int)")
            await client._fetch(f"DROP TABLE IF EXISTS public.{table}")
            await client.close()

    asyncio.run(run())
