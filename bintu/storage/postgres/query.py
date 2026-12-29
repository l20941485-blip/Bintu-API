"""Supabase-style table query builder that compiles to parameterized SQL.

Pure module: no database driver is imported here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_JSON_TYPES = {"json", "jsonb"}


def quote_ident(name: str) -> str:
    if not isinstance(name, str) or not _IDENT_RE.match(name):
        raise ValueError(f"invalid identifier: {name!r}")
    return f'"{name}"'


class JsonValue:
    """Marks a parameter that must be sent as json/jsonb."""

    __slots__ = ("value",)

    def __init__(self, value: Any) -> None:
        self.value = value

    def __eq__(self, other: object) -> bool:
        return isinstance(other, JsonValue) and other.value == self.value

    def __repr__(self) -> str:
        return f"JsonValue({self.value!r})"


@dataclass(frozen=True)
class Compiled:
    sql: str
    params: tuple


@dataclass
class QueryResult:
    data: Any
    count: int | None = None


class TableRunner(Protocol):
    async def run_table(self, query: TableQuery) -> list[dict[str, Any]]: ...


def _columns(cols: str) -> str:
    cols = cols.strip()
    if cols == "*":
        return "*"
    parts = [c.strip() for c in cols.split(",")]
    out = []
    for part in parts:
        if not _IDENT_RE.match(part):
            raise NotImplementedError(f"unsupported select expression: {part!r}")
        out.append(quote_ident(part))
    return ", ".join(out)


class TableQuery:
    def __init__(self, runner: TableRunner | None, table: str) -> None:
        self._runner = runner
        self.table = table
        quote_ident(table)
        self._op = "select"
        self._cols = "*"
        self._returning = "*"
        self._payload: Any = None
        self._on_conflict: list[str] | None = None
        self._filters: list[tuple[str, str, Any]] = []
        self._orders: list[tuple[str, bool]] = []
        self._limit: int | None = None
        self._single = False

    def select(self, columns: str = "*", **_: Any) -> TableQuery:
        if self._op == "select":
            self._cols = columns
        else:
            self._returning = columns
        return self

    def insert(self, data: Any, **_: Any) -> TableQuery:
        self._op, self._payload = "insert", data
        return self

    def update(self, data: dict[str, Any], **_: Any) -> TableQuery:
        self._op, self._payload = "update", data
        return self

    def delete(self, **_: Any) -> TableQuery:
        self._op = "delete"
        return self

    def upsert(self, data: Any, *, on_conflict: str | None = None, **_: Any) -> TableQuery:
        if not on_conflict:
            raise ValueError("upsert requires on_conflict")
        self._op, self._payload = "upsert", data
        self._on_conflict = [c.strip() for c in on_conflict.split(",")]
        return self

    def eq(self, column: str, value: Any) -> TableQuery:
        return self._f(column, "eq", value)

    def lt(self, column: str, value: Any) -> TableQuery:
        return self._f(column, "lt", value)

    def gt(self, column: str, value: Any) -> TableQuery:
        return self._f(column, "gt", value)

    def gte(self, column: str, value: Any) -> TableQuery:
        return self._f(column, "gte", value)

    def in_(self, column: str, values: Any) -> TableQuery:
        return self._f(column, "in", list(values))

    def is_(self, column: str, value: Any) -> TableQuery:
        return self._f(column, "is", value)

    def order(self, column: str, *, desc: bool = False, **_: Any) -> TableQuery:
        quote_ident(column)
        self._orders.append((column, bool(desc)))
        return self

    def limit(self, n: int) -> TableQuery:
        self._limit = int(n)
        return self

    def maybe_single(self) -> TableQuery:
        self._single = True
        return self

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)

        def unsupported(*_a: Any, **_k: Any) -> Any:
            raise NotImplementedError(f"table query method not supported: {name}")

        return unsupported

    def _f(self, column: str, op: str, value: Any) -> TableQuery:
        quote_ident(column)
        self._filters.append((column, op, value))
        return self

    @staticmethod
    def _value(col: str, value: Any, types: dict[str, str], params: list) -> str:
        t = types.get(col)
        if (t in _JSON_TYPES or t is None) and (isinstance(value, dict) or (t in _JSON_TYPES and value is not None)):
            value = JsonValue(value)
        params.append(value)
        return f"%s::{t}" if t else "%s"

    def _where(self, types: dict[str, str], params: list) -> str:
        clauses = []
        symbols = {"eq": "=", "lt": "<", "gt": ">", "gte": ">="}
        for col, op, value in self._filters:
            c = quote_ident(col)
            if op in symbols:
                clauses.append(f"{c} {symbols[op]} {self._value(col, value, types, params)}")
            elif op == "in":
                if not value:
                    clauses.append("FALSE")
                    continue
                t = types.get(col)
                params.append(value)
                clauses.append(f"{c} = ANY(%s::{t}[])" if t else f"{c} = ANY(%s)")
            elif op == "is":
                key = str(value).lower() if value is not None else "null"
                words = {"null": "NULL", "true": "TRUE", "false": "FALSE"}
                if key not in words:
                    raise ValueError(f"unsupported is_ value: {value!r}")
                clauses.append(f"{c} IS {words[key]}")
        return f" WHERE {' AND '.join(clauses)}" if clauses else ""

    def _rows(self) -> tuple[list[str], list[dict[str, Any]]]:
        rows = [self._payload] if isinstance(self._payload, dict) else list(self._payload or [])
        if not rows:
            raise ValueError("no rows to write")
        keys = list(rows[0])
        for row in rows:
            if set(row) != set(keys):
                raise ValueError("all rows must have the same columns")
        return keys, rows

    def compile(self, types: dict[str, str] | None = None) -> Compiled:
        types = types or {}
        params: list[Any] = []
        tbl = quote_ident(self.table)
        returning = f" RETURNING {_columns(self._returning)}"

        if self._op == "select":
            sql = f"SELECT {_columns(self._cols)} FROM {tbl}{self._where(types, params)}"
            if self._orders:
                sql += " ORDER BY " + ", ".join(f"{quote_ident(c)}{' DESC' if d else ''}" for c, d in self._orders)
            if self._limit is not None:
                sql += " LIMIT %s"
                params.append(self._limit)
            return Compiled(sql, tuple(params))

        if self._op == "delete":
            if not self._filters:
                raise ValueError("delete requires at least one filter")
            return Compiled(f"DELETE FROM {tbl}{self._where(types, params)}{returning}", tuple(params))

        if self._op == "update":
            if not self._filters:
                raise ValueError("update requires at least one filter")
            if not self._payload:
                raise ValueError("update requires values")
            sets = [f"{quote_ident(c)} = {self._value(c, v, types, params)}" for c, v in self._payload.items()]
            sql = f"UPDATE {tbl} SET {', '.join(sets)}{self._where(types, params)}{returning}"
            return Compiled(sql, tuple(params))

        keys, rows = self._rows()
        if not keys:
            return Compiled(f"INSERT INTO {tbl} DEFAULT VALUES{returning}", ())
        cols = ", ".join(quote_ident(k) for k in keys)
        groups = []
        for row in rows:
            groups.append("(" + ", ".join(self._value(k, row[k], types, params) for k in keys) + ")")
        sql = f"INSERT INTO {tbl} ({cols}) VALUES {', '.join(groups)}"
        if self._op == "upsert":
            conflict = [quote_ident(c) for c in self._on_conflict or []]
            update_cols = [k for k in keys if k not in (self._on_conflict or [])]
            sql += f" ON CONFLICT ({', '.join(conflict)})"
            if update_cols:
                sets = ", ".join(f"{quote_ident(k)} = EXCLUDED.{quote_ident(k)}" for k in update_cols)
                sql += f" DO UPDATE SET {sets}"
            else:
                sql += " DO NOTHING"
        return Compiled(sql + returning, tuple(params))

    async def execute(self) -> QueryResult:
        if self._runner is None:
            raise RuntimeError("query has no runner")
        rows = await self._runner.run_table(self)
        if self._single:
            if len(rows) > 1:
                raise ValueError("maybe_single matched more than one row")
            return QueryResult(rows[0] if rows else None)
        return QueryResult(rows)
