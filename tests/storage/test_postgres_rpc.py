import asyncio

import pytest

from bintu.storage.postgres.client import PostgresClient
from bintu.storage.postgres.query import JsonValue
from bintu.storage.postgres.rpc import build_call, parse_spec, select_function, shape_result


def spec_row(**kw):
    base = {
        "name": "fn",
        "returns_set": False,
        "return_type": "jsonb",
        "return_typtype": "b",
        "arg_names": ["p_user_id", "p_ids", "p_meta"],
        "arg_modes": None,
        "arg_types": ["uuid", "uuid[]", "jsonb"],
        "n_defaults": 0,
    }
    base.update(kw)
    return base


def test_parse_spec_drops_out_args():
    s = parse_spec(
        spec_row(
            arg_names=["p_a", "id", "name"],
            arg_modes=["i", "t", "t"],
            arg_types=["uuid"],
            returns_set=True,
            return_type="record",
            return_typtype="p",
        )
    )
    assert s.arg_names == ("p_a",) and s.composite and s.returns_set


def test_parse_spec_unnamed_args_unsupported():
    assert parse_spec(spec_row(arg_names=None)) is None


def test_build_call_casts_and_wraps_json():
    s = parse_spec(spec_row())
    sql, args = build_call(s, {"p_user_id": "u", "p_ids": ["a"], "p_meta": {"k": 1}})
    assert sql == ('SELECT * FROM "public"."fn"("p_user_id" => %s::uuid, "p_ids" => %s::uuid[], "p_meta" => %s::jsonb)')
    assert args == ("u", ["a"], JsonValue({"k": 1}))


def test_select_function_overloads_and_defaults():
    a = parse_spec(spec_row(arg_names=["p_a"], arg_types=["uuid"]))
    b = parse_spec(spec_row(arg_names=["p_a", "p_b"], arg_types=["uuid", "int"], n_defaults=1))
    assert select_function([a, b], "fn", ["p_a"]) in (a, b)
    assert select_function([a, b], "fn", ["p_a", "p_b"]) is b
    with pytest.raises(LookupError):
        select_function([a], "fn", ["p_z"])
    with pytest.raises(LookupError):
        select_function([b], "fn", [])


def test_shape_result():
    scalar = parse_spec(spec_row())
    assert shape_result(scalar, [{"fn": {"deleted": True}}]) == {"deleted": True}
    assert shape_result(scalar, []) is None
    table = parse_spec(spec_row(returns_set=True, return_type="record", return_typtype="p"))
    assert shape_result(table, [{"a": 1}]) == [{"a": 1}]
    setof = parse_spec(spec_row(returns_set=True, return_type="uuid", return_typtype="b"))
    assert shape_result(setof, [{"fn": "x"}, {"fn": "y"}]) == ["x", "y"]
    void = parse_spec(spec_row(return_type="void", return_typtype="p"))
    assert shape_result(void, [{"fn": ""}]) is None


def test_client_rpc_end_to_end_with_fake_fetch():
    client = PostgresClient("postgresql://unused")
    seen = []

    async def fake_fetch(sql, params=()):
        seen.append((sql, params))
        if "pg_proc" in sql:
            return [
                spec_row(
                    name="list_docs",
                    returns_set=True,
                    return_type="record",
                    return_typtype="p",
                    arg_names=["p_user_id"],
                    arg_types=["uuid"],
                )
            ]
        return [{"document_id": "d1", "total": 1}]

    client._fetch = fake_fetch
    res = asyncio.run(client.rpc("list_docs", {"p_user_id": "u"}).execute())
    assert res.data == [{"document_id": "d1", "total": 1}]
    assert seen[-1][0] == 'SELECT * FROM "public"."list_docs"("p_user_id" => %s::uuid)'
    asyncio.run(client.rpc("list_docs", {"p_user_id": "u"}).execute())
    assert sum("pg_proc" in s for s, _ in seen) == 1


def test_client_table_uses_column_types():
    client = PostgresClient("postgresql://unused")
    seen = []

    async def fake_fetch(sql, params=()):
        seen.append((sql, params))
        if "pg_attribute" in sql:
            return [{"name": "document_id", "type": "uuid"}]
        return [{"document_id": "d1"}]

    client._fetch = fake_fetch
    res = asyncio.run(client.table("documents").select("document_id").in_("document_id", ["d1"]).execute())
    assert res.data == [{"document_id": "d1"}]
    assert "ANY(%s::uuid[])" in seen[-1][0]
