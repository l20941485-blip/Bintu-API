from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from bintu.api.routes import admin
from bintu.identity.service import IdentityService


class Query:
    def __init__(self, rows):
        self.rows = rows
        self.op = "select"
        self.payload = None
        self.cols = None
        self.filters = []

    def select(self, cols):
        self.op, self.cols = "select", cols.split(",")
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def update(self, values):
        self.op, self.payload = "update", values
        return self

    def eq(self, column, value):
        self.filters.append((column, "eq", value))
        return self

    def is_(self, column, value):
        self.filters.append((column, "is", value))
        return self

    def order(self, *args, **kwargs):
        return self

    def _match(self, row):
        for column, kind, value in self.filters:
            if kind == "eq" and row.get(column) != value:
                return False
            if kind == "is" and value == "null" and row.get(column) is not None:
                return False
        return True

    def execute(self):
        if self.op == "insert":
            row = {
                "id": str(uuid4()),
                "created_at": "t",
                "last_used_at": None,
                "revoked_at": None,
                **self.payload,
            }
            self.rows.append(row)
            return SimpleNamespace(data=[{"id": row["id"]}])
        hits = [r for r in self.rows if self._match(r)]
        if self.op == "update":
            for row in hits:
                row.update(self.payload)
            return SimpleNamespace(data=[dict(r) for r in hits])
        return SimpleNamespace(
            data=[{k: r[k] for k in self.cols if k in r} for r in hits]
        )


class FakeClient:
    def __init__(self):
        self.rows = []
        self.rpc_calls = []

    def table(self, name):
        assert name == "api_keys"
        return Query(self.rows)

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        data = [
            {"day": "2026-12-18", "source": "rest", "feature": "context_tokens",
             "quantity": 120, "events": 3}
        ]
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=data))


@pytest.fixture
def setup(monkeypatch):
    async def fake_auth(request):
        return IdentityService.principal_for_user("11111111-1111-1111-1111-111111111111")

    monkeypatch.setattr(admin, "authenticate_principal", fake_auth)
    app = FastAPI()
    app.include_router(admin.router)
    app.state.supabase_client = FakeClient()
    return TestClient(app), app


def test_create_list_and_revoke_key(setup):
    client, _ = setup
    created = client.post("/admin/v1/keys", json={"name": " prod ", "scopes": ["read"]})
    assert created.status_code == 201
    body = created.json()
    assert body["secret"].startswith("bintu_") and body["name"] == "prod"
    assert created.headers["cache-control"] == "no-store"

    listed = client.get("/admin/v1/keys").json()["keys"]
    assert [k["name"] for k in listed] == ["prod"]
    assert "key_hash" not in listed[0] and "secret" not in listed[0]

    assert client.delete(f"/admin/v1/keys/{body['api_key_id']}").status_code == 204
    assert client.delete(f"/admin/v1/keys/{body['api_key_id']}").status_code == 404


def test_key_limit_and_validation(setup):
    client, _ = setup
    for i in range(admin.MAX_ACTIVE_KEYS):
        assert client.post("/admin/v1/keys", json={"name": f"k{i}"}).status_code == 201
    assert client.post("/admin/v1/keys", json={"name": "extra"}).status_code == 409
    assert client.post("/admin/v1/keys", json={"name": "  "}).status_code == 422
    assert client.post("/admin/v1/keys", json={"name": "x", "scopes": ["BAD SCOPE"]}).status_code == 422


def test_api_key_principal_is_rejected(setup, monkeypatch):
    client, _ = setup

    async def api_key_auth(request):
        return IdentityService.principal_for_api_key("u1", ("read",))

    monkeypatch.setattr(admin, "authenticate_principal", api_key_auth)
    assert client.get("/admin/v1/keys").status_code == 403
    assert client.post("/admin/v1/keys", json={"name": "x"}).status_code == 403


def test_usage_summary_and_bounds(setup):
    client, app = setup
    response = client.get("/admin/v1/usage?days=7")
    assert response.status_code == 200
    assert response.json()["rows"][0]["feature"] == "context_tokens"
    name, params = app.state.supabase_client.rpc_calls[0]
    assert name == "admin_usage_summary"
    assert params["p_identity"] == "11111111-1111-1111-1111-111111111111"
    assert client.get("/admin/v1/usage?days=500").status_code == 422
    assert client.get("/admin/v1/usage?days=0").status_code == 422
