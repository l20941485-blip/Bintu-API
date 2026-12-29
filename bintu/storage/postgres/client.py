"""Async Postgres client exposing the subset of the Supabase client API Bintu uses."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from bintu.storage.postgres.normalize import normalize_row, normalize_value
from bintu.storage.postgres.query import JsonValue, TableQuery, quote_ident
from bintu.storage.postgres.rpc import (
    FUNCTION_SPEC_SQL,
    build_call,
    parse_spec,
    select_function,
    shape_result,
)

_COLUMNS_SQL = """
SELECT a.attname AS name, format_type(a.atttypid, NULL) AS type
FROM pg_attribute a
WHERE a.attrelid = to_regclass(%s) AND a.attnum > 0 AND NOT a.attisdropped
"""


@dataclass
class RpcResult:
    data: Any


class RpcRequest:
    def __init__(self, client: PostgresClient, name: str, params: dict[str, Any] | None) -> None:
        self._client = client
        self._name = name
        self._params = dict(params or {})

    async def execute(self) -> RpcResult:
        return RpcResult(await self._client.call_rpc(self._name, self._params))


class PostgresClient:
    def __init__(self, database_url: str, *, pool_max: int = 10, schema: str = "public") -> None:
        self._url = database_url
        self._pool_max = pool_max
        self._schema = schema
        self._pool: Any = None
        self._lock = asyncio.Lock()
        self._column_cache: dict[str, dict[str, str]] = {}
        self._function_cache: dict[str, list] = {}

    def table(self, name: str) -> TableQuery:
        return TableQuery(self, name)

    def rpc(self, name: str, params: dict[str, Any] | None = None) -> RpcRequest:
        return RpcRequest(self, name, params)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    aclose = close

    async def _get_pool(self) -> Any:
        if self._pool is None:
            async with self._lock:
                if self._pool is None:
                    from psycopg.rows import dict_row
                    from psycopg_pool import AsyncConnectionPool

                    pool = AsyncConnectionPool(
                        self._url,
                        min_size=1,
                        max_size=self._pool_max,
                        open=False,
                        kwargs={"row_factory": dict_row},
                    )
                    await pool.open(wait=True, timeout=10)
                    self._pool = pool
        return self._pool

    @staticmethod
    def _adapt(params: tuple) -> tuple:
        if not any(isinstance(p, JsonValue) for p in params):
            return params
        from psycopg.types.json import Jsonb

        return tuple(Jsonb(p.value) if isinstance(p, JsonValue) else p for p in params)

    async def _fetch(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        pool = await self._get_pool()
        async with pool.connection() as conn:
            cur = await conn.execute(sql, self._adapt(params))
            if cur.description is None:
                return []
            return list(await cur.fetchall())

    async def _column_types(self, table: str) -> dict[str, str]:
        if table not in self._column_cache:
            qualified = f"{quote_ident(self._schema)}.{quote_ident(table)}"
            rows = await self._fetch(_COLUMNS_SQL, (qualified,))
            self._column_cache[table] = {r["name"]: r["type"] for r in rows}
        return self._column_cache[table]

    async def run_table(self, query: TableQuery) -> list[dict[str, Any]]:
        types = await self._column_types(query.table)
        compiled = query.compile(types)
        rows = await self._fetch(compiled.sql, compiled.params)
        return [normalize_row(r) for r in rows]

    async def _function_specs(self, name: str) -> list:
        if name not in self._function_cache:
            rows = await self._fetch(FUNCTION_SPEC_SQL, (self._schema, name))
            self._function_cache[name] = [s for s in map(parse_spec, rows) if s is not None]
        return self._function_cache[name]

    async def call_rpc(self, name: str, params: dict[str, Any]) -> Any:
        specs = await self._function_specs(name)
        spec = select_function(specs, name, params.keys())
        sql, args = build_call(spec, params, self._schema)
        rows = await self._fetch(sql, args)
        return normalize_value(shape_result(spec, rows))
