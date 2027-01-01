import asyncio

import pytest

from bintu.storage.postgres.query import JsonValue, TableQuery


def q(table="documents"):
    return TableQuery(None, table)


def test_select_with_filters_order_limit():
    c = (
        q()
        .select("document_id,source_metadata")
        .in_("document_id", ["a", "b"])
        .is_("revoked_at", "null")
        .eq("user_id", "u1")
        .gte("created_at", "2026-01-01")
        .order("created_at", desc=True)
        .limit(5)
        .compile()
    )
    assert c.sql == (
        'SELECT "document_id", "source_metadata" FROM "documents"'
        ' WHERE "document_id" = ANY(%s) AND "revoked_at" IS NULL AND "user_id" = %s'
        ' AND "created_at" >= %s ORDER BY "created_at" DESC LIMIT %s'
    )
    assert c.params == (["a", "b"], "u1", "2026-01-01", 5)


def test_types_add_casts_and_wrap_json():
    types = {"id": "uuid", "meta": "jsonb", "tags": "text[]"}
    c = q("t").insert({"id": "x", "meta": {"a": 1}, "tags": ["p"]}).compile(types)
    assert c.sql == ('INSERT INTO "t" ("id", "meta", "tags") VALUES (%s::uuid, %s::jsonb, %s::text[]) RETURNING *')
    assert c.params == ("x", JsonValue({"a": 1}), ["p"])
    c = q("t").select("*").in_("id", ["x"]).compile(types)
    assert "ANY(%s::uuid[])" in c.sql


def test_empty_in_is_false():
    assert q().select().in_("id", []).compile().sql == 'SELECT * FROM "documents" WHERE FALSE'


def test_update_and_returning():
    c = q("api_keys").update({"revoked_at": "now"}).eq("id", "k").is_("revoked_at", "null").compile()
    assert c.sql == ('UPDATE "api_keys" SET "revoked_at" = %s WHERE "id" = %s AND "revoked_at" IS NULL RETURNING *')
    assert c.params == ("now", "k")


def test_update_and_delete_require_filter():
    with pytest.raises(ValueError):
        q().update({"a": 1}).compile()
    with pytest.raises(ValueError):
        q().delete().compile()


def test_delete():
    c = q("t").delete().eq("id", "1").compile()
    assert c.sql == 'DELETE FROM "t" WHERE "id" = %s RETURNING *'


def test_upsert_privacy_conflict_target():
    c = (
        q("privacy_consents")
        .upsert(
            {"user_id": "u", "document": "tos", "version": "1", "accepted": True},
            on_conflict="user_id,document,version",
        )
        .compile()
    )
    assert c.sql == (
        'INSERT INTO "privacy_consents" ("user_id", "document", "version", "accepted")'
        ' VALUES (%s, %s, %s, %s) ON CONFLICT ("user_id", "document", "version")'
        ' DO UPDATE SET "accepted" = EXCLUDED."accepted" RETURNING *'
    )


def test_upsert_cache_conflict_target_and_do_nothing():
    key = "url,render_js,include_nav,include_header,include_footer"
    c = (
        q("cache")
        .upsert(
            {
                "url": "u",
                "body": "b",
                "render_js": False,
                "include_nav": True,
                "include_header": True,
                "include_footer": True,
            },
            on_conflict=key,
        )
        .compile()
    )
    assert 'ON CONFLICT ("url", "render_js", "include_nav", "include_header", "include_footer")' in c.sql
    assert 'DO UPDATE SET "body" = EXCLUDED."body"' in c.sql
    c = q("t").upsert({"a": 1}, on_conflict="a").compile()
    assert c.sql.endswith('ON CONFLICT ("a") DO NOTHING RETURNING *')


def test_upsert_requires_on_conflict():
    with pytest.raises(ValueError):
        q().upsert({"a": 1})


def test_multi_row_insert_requires_same_columns():
    c = q("t").insert([{"a": 1}, {"a": 2}]).compile()
    assert c.sql == 'INSERT INTO "t" ("a") VALUES (%s), (%s) RETURNING *'
    with pytest.raises(ValueError):
        q("t").insert([{"a": 1}, {"b": 2}]).compile()


def test_identifier_validation():
    with pytest.raises(ValueError):
        q('x"; drop table y; --')
    with pytest.raises(ValueError):
        q().eq("a b", 1)
    with pytest.raises(NotImplementedError):
        q().select("a, b(c)").compile()


def test_unsupported_method_names_itself():
    with pytest.raises(NotImplementedError, match="neq"):
        q().neq("a", 1)


def test_is_values():
    assert q().is_("a", "true").compile().sql.endswith('"a" IS TRUE')
    with pytest.raises(ValueError):
        q().is_("a", "maybe").compile()


class _Runner:
    def __init__(self, rows):
        self.rows = rows

    async def run_table(self, query):
        return self.rows


def test_maybe_single_semantics():
    run = lambda rows: asyncio.run(TableQuery(_Runner(rows), "t").select().maybe_single().execute())
    assert run([]).data is None
    assert run([{"a": 1}]).data == {"a": 1}
    with pytest.raises(ValueError):
        run([{"a": 1}, {"a": 2}])


def test_list_result_default():
    res = asyncio.run(TableQuery(_Runner([{"a": 1}]), "t").select().execute())
    assert res.data == [{"a": 1}] and res.count is None
