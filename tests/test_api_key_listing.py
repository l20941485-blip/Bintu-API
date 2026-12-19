import asyncio
from types import SimpleNamespace

from bintu.identity.service import IdentityService
from bintu.identity.supabase import SupabaseAPIKeyRepository


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def select(self, columns):
        self.calls.append(("select", columns))
        return self

    def eq(self, column, value):
        self.calls.append(("eq", column, value))
        return self

    def order(self, column, desc=False):
        self.calls.append(("order", column, desc))
        return self

    def execute(self):
        return SimpleNamespace(data=self.rows)


class FakeClient:
    def __init__(self, rows):
        self.query = FakeQuery(rows)

    def table(self, name):
        assert name == "api_keys"
        return self.query


def test_list_api_keys_scopes_to_user_and_never_selects_hash():
    rows = [{"id": "k1", "name": "prod", "scopes": [], "revoked_at": None}]
    client = FakeClient(rows)
    service = IdentityService(SupabaseAPIKeyRepository(client))

    result = asyncio.run(service.list_api_keys(user_id="u1"))

    assert result == rows
    select = next(c for c in client.query.calls if c[0] == "select")
    assert "key_hash" not in select[1]
    assert ("eq", "user_id", "u1") in client.query.calls
    assert ("order", "created_at", True) in client.query.calls


def test_list_api_keys_handles_empty_result():
    service = IdentityService(SupabaseAPIKeyRepository(FakeClient(None)))
    assert asyncio.run(service.list_api_keys(user_id="u1")) == []
