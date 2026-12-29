"""RPC (SQL function) introspection and call building. Pure, no driver import."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from bintu.storage.postgres.query import JsonValue, quote_ident

FUNCTION_SPEC_SQL = """
SELECT p.proname AS name,
       p.proretset AS returns_set,
       format_type(p.prorettype, NULL) AS return_type,
       t.typtype AS return_typtype,
       p.proargnames AS arg_names,
       p.proargmodes::text[] AS arg_modes,
       ARRAY(SELECT format_type(x, NULL)
             FROM unnest(p.proargtypes::oid[]) WITH ORDINALITY AS u(x, i)
             ORDER BY i) AS arg_types,
       p.pronargdefaults AS n_defaults
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
JOIN pg_type t ON t.oid = p.prorettype
WHERE n.nspname = %s AND p.proname = %s
"""


@dataclass(frozen=True)
class FunctionSpec:
    name: str
    arg_names: tuple[str, ...]
    arg_types: tuple[str, ...]
    n_defaults: int
    returns_set: bool
    return_type: str
    composite: bool

    @property
    def required(self) -> frozenset[str]:
        return frozenset(self.arg_names[: len(self.arg_names) - self.n_defaults])


def parse_spec(row: dict[str, Any]) -> FunctionSpec | None:
    types = tuple(row.get("arg_types") or ())
    names = row.get("arg_names")
    modes = row.get("arg_modes")
    if names is None:
        names = []
    elif modes:
        names = [n for n, m in zip(names, modes, strict=True) if m in ("i", "b", "v")]
    names = tuple(names)
    if len(names) != len(types) or any(not n for n in names):
        return None
    return FunctionSpec(
        name=row["name"],
        arg_names=names,
        arg_types=types,
        n_defaults=int(row.get("n_defaults") or 0),
        returns_set=bool(row["returns_set"]),
        return_type=row["return_type"],
        composite=row["return_typtype"] in ("c", "p") and row["return_type"] != "void",
    )


def select_function(specs: list[FunctionSpec], name: str, provided: Any) -> FunctionSpec:
    provided = set(provided)
    matches = [s for s in specs if provided <= set(s.arg_names) and s.required <= provided]
    if not matches:
        raise LookupError(f"no function {name}({', '.join(sorted(provided))})")
    if len(matches) > 1:
        exact = [s for s in matches if set(s.arg_names) == provided]
        if len(exact) != 1:
            raise LookupError(f"ambiguous overload for {name}({', '.join(sorted(provided))})")
        return exact[0]
    return matches[0]


def build_call(spec: FunctionSpec, params: dict[str, Any], schema: str = "public") -> tuple[str, tuple]:
    parts: list[str] = []
    args: list[Any] = []
    for arg_name, arg_type in zip(spec.arg_names, spec.arg_types, strict=True):
        if arg_name not in params:
            continue
        value = params[arg_name]
        if arg_type in ("json", "jsonb") and value is not None:
            value = JsonValue(value)
        parts.append(f"{quote_ident(arg_name)} => %s::{arg_type}")
        args.append(value)
    sql = f"SELECT * FROM {quote_ident(schema)}.{quote_ident(spec.name)}({', '.join(parts)})"
    return sql, tuple(args)


def shape_result(spec: FunctionSpec, rows: list[dict[str, Any]]) -> Any:
    if spec.return_type == "void":
        return None
    if spec.returns_set:
        if spec.composite:
            return rows
        return [next(iter(r.values())) for r in rows]
    if not rows:
        return None
    return rows[0] if spec.composite else next(iter(rows[0].values()))
