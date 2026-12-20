from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from bintu.api.routes.admin import admin_principal, router


class FakeQuery:
    def __init__(self, rows, fail=False):
        self.rows = rows
        self.fail = fail

    def select(self, *args, **kwargs):
        return self

    def eq(self, column, value):
        self.rows = [r for r in self.rows if r.get(column) == value]
        return self

    def in_(self, column, values):
        self.rows = [r for r in self.rows if r.get(column) in values]
        return self

    def execute(self):
        if self.fail:
            raise RuntimeError("lookup failed")
        return SimpleNamespace(data=self.rows)


class FakeClient:
    def __init__(self, tables, failing=()):
        self.tables = tables
        self.failing = set(failing)

    def table(self, name):
        return FakeQuery(list(self.tables.get(name, [])), fail=name in self.failing)


def make_client(tables, failing=()):
    app = FastAPI()
    app.include_router(router)
    app.state.supabase_client = FakeClient(tables, failing)
    app.dependency_overrides[admin_principal] = lambda: SimpleNamespace(
        user_id="u1", identity_type="user"
    )
    return TestClient(app)


MEMBERS = [
    {"organization_id": "o2", "user_id": "u1", "role": "member"},
    {"organization_id": "o1", "user_id": "u1", "role": "owner"},
    {"organization_id": "o3", "user_id": "other", "role": "owner"},
]
ORGS = [
    {"id": "o1", "name": "Zeta Lab"},
    {"id": "o2", "name": "alpha Library"},
    {"id": "o3", "name": "Not Mine"},
]


def test_lists_only_my_organizations_sorted_by_name():
    client = make_client({"organization_members": MEMBERS, "organizations": ORGS})
    body = client.get("/admin/v1/organizations").json()
    assert body["organizations"] == [
        {"id": "o2", "name": "alpha Library", "role": "member"},
        {"id": "o1", "name": "Zeta Lab", "role": "owner"},
    ]


def test_falls_back_to_id_when_name_lookup_fails():
    client = make_client(
        {"organization_members": MEMBERS, "organizations": ORGS}, failing={"organizations"}
    )
    body = client.get("/admin/v1/organizations").json()
    assert [o["name"] for o in body["organizations"]] == ["o1", "o2"]


def test_no_memberships_returns_empty_list():
    client = make_client({"organization_members": [], "organizations": ORGS})
    assert client.get("/admin/v1/organizations").json() == {"organizations": []}
