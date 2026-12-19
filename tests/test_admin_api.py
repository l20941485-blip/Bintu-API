from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from bintu.api.routes import admin
from bintu.identity.service import IdentityService

USER = "11111111-1111-1111-1111-111111111111"
ORG = "22222222-2222-2222-2222-222222222222"


class Query:
    def __init__(self, rows):
        self.rows = rows
        self.op = "select"
        self.payload = None
        self.cols = None
        self.filters = []
        self.max = None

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

    def gte(self, column, value):
        self.filters.append((column, "gte", value))
        return self

    def limit(self, count):
        self.max = count
        return self

    def lt(self, column, value):
        self.filters.append((column, "lt", value))
        return self

    def delete(self):
        self.op = "delete"
        return self

    def _match(self, row):
        for column, kind, value in self.filters:
            if kind == "eq" and row.get(column) != value:
                return False
            if kind == "is" and value == "null" and row.get(column) is not None:
                return False
            if kind == "gte" and (row.get(column) is None or not row[column] >= value):
                return False
            if kind == "lt" and (row.get(column) is None or not row[column] < value):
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
        if self.op == "delete":
            for row in hits:
                self.rows.remove(row)
            return SimpleNamespace(data=[dict(r) for r in hits])
        if self.op == "update":
            for row in hits:
                row.update(self.payload)
            return SimpleNamespace(data=[dict(r) for r in hits])
        return SimpleNamespace(
            data=[{k: r[k] for k in self.cols if k in r} for r in hits[: self.max]]
        )


class FakeClient:
    def __init__(self):
        self.keys = []
        self.members = []
        self.feedback = []
        self.requests = []
        self.rpc_calls = []

    def table(self, name):
        return Query({
                "api_keys": self.keys,
                "organization_members": self.members,
                "feedback": self.feedback,
                "request_log": self.requests,
            }[name])

    def rpc(self, name, params):
        self.rpc_calls.append((name, params))
        data = [{"day": "2026-12-18", "source": "rest", "feature": "context_tokens",
                 "quantity": 120, "events": 3}]
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=data))


@pytest.fixture
def setup(monkeypatch):
    async def fake_auth(request):
        return IdentityService.principal_for_user(USER)

    monkeypatch.setattr(admin, "authenticate_principal", fake_auth)
    app = FastAPI()
    app.include_router(admin.router)
    app.state.supabase_client = FakeClient()
    return TestClient(app), app.state.supabase_client


def join(fake, role):
    fake.members.append({"organization_id": ORG, "user_id": USER, "role": role})


def test_create_list_and_revoke_personal_key(setup):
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
    assert client.post(
        "/admin/v1/keys", json={"name": "x", "scopes": ["BAD SCOPE"]}
    ).status_code == 422


def test_api_key_principal_is_rejected(setup, monkeypatch):
    client, _ = setup

    async def api_key_auth(request):
        return IdentityService.principal_for_api_key("u1", ("read",))

    monkeypatch.setattr(admin, "authenticate_principal", api_key_auth)
    assert client.get("/admin/v1/keys").status_code == 403
    assert client.post("/admin/v1/keys", json={"name": "x"}).status_code == 403


def test_personal_usage_and_bounds(setup):
    client, fake = setup
    response = client.get("/admin/v1/usage?days=7")
    assert response.status_code == 200
    assert response.json()["rows"][0]["feature"] == "context_tokens"
    name, params = fake.rpc_calls[0]
    assert name == "admin_usage_summary" and params["p_identity"] == USER
    assert client.get("/admin/v1/usage?days=500").status_code == 422
    assert client.get("/admin/v1/usage?days=0").status_code == 422


def test_non_member_gets_404(setup):
    client, _ = setup
    assert client.get(f"/admin/v1/keys?organization_id={ORG}").status_code == 404
    assert client.get(f"/admin/v1/usage?organization_id={ORG}").status_code == 404


@pytest.mark.parametrize(
    ("role", "list_keys", "manage_keys", "view_usage"),
    [
        ("owner", 200, 201, 200),
        ("admin", 200, 201, 200),
        ("member", 200, 403, 200),
        ("viewer", 403, 403, 200),
    ],
)
def test_role_matrix(setup, role, list_keys, manage_keys, view_usage):
    client, fake = setup
    join(fake, role)
    assert client.get(f"/admin/v1/keys?organization_id={ORG}").status_code == list_keys
    created = client.post("/admin/v1/keys", json={"name": "org", "organization_id": ORG})
    assert created.status_code == manage_keys
    usage = client.get(f"/admin/v1/usage?organization_id={ORG}")
    assert usage.status_code == view_usage
    if view_usage == 200:
        assert fake.rpc_calls[-1][0] == "admin_org_usage_summary"
        assert fake.rpc_calls[-1][1]["p_organization_id"] == ORG


def test_org_admin_can_revoke_teammates_key(setup):
    client, fake = setup
    join(fake, "admin")
    key_id = str(uuid4())
    fake.keys.append({
        "id": key_id, "user_id": "someone-else", "organization_id": ORG,
        "name": "theirs", "scopes": [], "created_at": "t",
        "last_used_at": None, "revoked_at": None,
    })
    assert client.delete(f"/admin/v1/keys/{key_id}").status_code == 404
    assert client.delete(f"/admin/v1/keys/{key_id}?organization_id={ORG}").status_code == 204
    assert fake.keys[0]["revoked_at"] is not None


def test_member_cannot_revoke_org_key(setup):
    client, fake = setup
    join(fake, "member")
    key_id = str(uuid4())
    assert client.delete(f"/admin/v1/keys/{key_id}?organization_id={ORG}").status_code == 403


OTHER = "33333333-3333-3333-3333-333333333333"


def add_member(fake, user_id, role):
    fake.members.append(
        {"organization_id": ORG, "user_id": user_id, "role": role, "created_at": "t"}
    )


def org_key(fake, user_id):
    fake.keys.append({
        "id": str(uuid4()), "user_id": user_id, "organization_id": ORG,
        "name": "k", "scopes": [], "created_at": "t",
        "last_used_at": None, "revoked_at": None,
    })


@pytest.mark.parametrize(("role", "expected"), [("owner", 200), ("admin", 200), ("member", 403), ("viewer", 403)])
def test_member_list_permissions(setup, role, expected):
    client, fake = setup
    join(fake, role)
    assert client.get(f"/admin/v1/organizations/{ORG}/members").status_code == expected


def test_only_owner_changes_roles(setup):
    client, fake = setup
    join(fake, "admin")
    add_member(fake, OTHER, "member")
    url = f"/admin/v1/organizations/{ORG}/members/{OTHER}"
    assert client.patch(url, json={"role": "admin"}).status_code == 403
    fake.members[0]["role"] = "owner"
    assert client.patch(url, json={"role": "admin"}).status_code == 200
    assert fake.members[1]["role"] == "admin"
    assert client.patch(url, json={"role": "root"}).status_code == 422


def test_last_owner_cannot_be_demoted_or_leave(setup):
    client, fake = setup
    join(fake, "owner")
    url = f"/admin/v1/organizations/{ORG}/members/{USER}"
    assert client.patch(url, json={"role": "member"}).status_code == 409
    assert client.delete(url).status_code == 409
    add_member(fake, OTHER, "owner")
    assert client.patch(url, json={"role": "member"}).status_code == 200


def test_removal_revokes_that_members_org_keys(setup):
    client, fake = setup
    join(fake, "owner")
    add_member(fake, OTHER, "member")
    org_key(fake, OTHER)
    org_key(fake, USER)
    response = client.delete(f"/admin/v1/organizations/{ORG}/members/{OTHER}")
    assert response.status_code == 204
    assert [m["user_id"] for m in fake.members] == [USER]
    assert fake.keys[0]["revoked_at"] is not None
    assert fake.keys[1]["revoked_at"] is None


def test_member_can_leave_but_not_remove_others(setup):
    client, fake = setup
    join(fake, "member")
    add_member(fake, OTHER, "viewer")
    assert client.delete(f"/admin/v1/organizations/{ORG}/members/{OTHER}").status_code == 403
    assert client.delete(f"/admin/v1/organizations/{ORG}/members/{USER}").status_code == 204
    assert [m["user_id"] for m in fake.members] == [OTHER]


def test_unknown_member_is_404(setup):
    client, fake = setup
    join(fake, "owner")
    assert client.delete(f"/admin/v1/organizations/{ORG}/members/{OTHER}").status_code == 404
    assert client.patch(
        f"/admin/v1/organizations/{ORG}/members/{OTHER}", json={"role": "member"}
    ).status_code == 404


def test_submit_and_list_own_feedback(setup):
    client, fake = setup
    fake.feedback.append({"id": "x", "user_id": OTHER, "category": "bug", "message": "theirs"})
    created = client.post(
        "/admin/v1/feedback",
        json={"category": "idea", "message": "  Add CSV export  ", "page": "/usage"},
    )
    assert created.status_code == 201 and created.json()["status"] == "new"
    mine = client.get("/admin/v1/feedback").json()["feedback"]
    assert [f["message"] for f in mine] == ["Add CSV export"]


def test_feedback_validation(setup):
    client, _ = setup
    assert client.post("/admin/v1/feedback", json={"category": "bug", "message": "  "}).status_code == 422
    assert client.post("/admin/v1/feedback", json={"category": "rant", "message": "hello there"}).status_code == 422
    assert client.post("/admin/v1/feedback", json={"category": "bug", "message": "x" * 2001}).status_code == 422


def test_feedback_rate_limit(setup):
    client, _ = setup
    body = {"category": "other", "message": "hello there"}
    for _ in range(admin.FEEDBACK_HOURLY_LIMIT):
        assert client.post("/admin/v1/feedback", json=body).status_code == 201
    limited = client.post("/admin/v1/feedback", json=body)
    assert limited.status_code == 429 and limited.headers["retry-after"] == "3600"


def test_org_feedback_requires_membership(setup):
    client, fake = setup
    body = {"category": "bug", "message": "hello there", "organization_id": ORG}
    assert client.post("/admin/v1/feedback", json=body).status_code == 404
    join(fake, "viewer")
    assert client.post("/admin/v1/feedback", json=body).status_code == 201
    assert fake.feedback[-1]["organization_id"] == ORG


def log_row(user_id, status, occurred_at, endpoint="/v1/scrape/{item}", org=None, key=None):
    return {
        "id": str(uuid4()), "occurred_at": occurred_at, "user_id": user_id,
        "organization_id": org, "api_key_id": key, "request_id": "r", "source": "rest",
        "method": "POST", "endpoint": endpoint, "status_code": status, "latency_ms": 5,
        "feature": "context_tokens", "quantity": 10, "cache_hit": False,
        "target_host": "example.com",
    }


def test_requests_personal_filters_and_pagination(setup):
    client, fake = setup
    fake.requests += [
        log_row(USER, 200, "2026-12-18T10:03:00"),
        log_row(USER, 500, "2026-12-18T10:02:00"),
        log_row(OTHER, 200, "2026-12-18T10:01:30"),
        log_row(USER, 404, "2026-12-18T10:01:00", endpoint="/v1/chunks"),
    ]
    everything = client.get("/admin/v1/requests").json()["requests"]
    assert len(everything) == 3 and all("user_id" not in r for r in everything)
    assert [r["status_code"] for r in client.get("/admin/v1/requests?status_class=5xx").json()["requests"]] == [500]
    assert [r["status_code"] for r in client.get("/admin/v1/requests?status_class=4xx").json()["requests"]] == [404]
    assert len(client.get("/admin/v1/requests?endpoint=/v1/chunks").json()["requests"]) == 1
    page = client.get("/admin/v1/requests?limit=2").json()
    assert len(page["requests"]) == 2 and page["next_before"] == "2026-12-18T10:02:00"
    rest = client.get("/admin/v1/requests", params={"before": page["next_before"]}).json()
    assert [r["status_code"] for r in rest["requests"]] == [404] and rest["next_before"] is None
    assert client.get("/admin/v1/requests?status_class=3xx").status_code == 422
    assert client.get("/admin/v1/requests?limit=0").status_code == 422


@pytest.mark.parametrize(("role", "expected"), [("owner", 200), ("admin", 200), ("member", 200), ("viewer", 403)])
def test_requests_org_roles(setup, role, expected):
    client, fake = setup
    join(fake, role)
    fake.requests.append(log_row(OTHER, 200, "2026-12-18T10:00:00", org=ORG))
    response = client.get(f"/admin/v1/requests?organization_id={ORG}")
    assert response.status_code == expected
    if expected == 200:
        assert len(response.json()["requests"]) == 1


def test_requests_non_member_and_key_filter(setup):
    client, fake = setup
    assert client.get(f"/admin/v1/requests?organization_id={ORG}").status_code == 404
    key = "44444444-4444-4444-4444-444444444444"
    fake.requests += [
        log_row(USER, 200, "2026-12-18T10:02:00", key=key),
        log_row(USER, 200, "2026-12-18T10:01:00", key=None),
    ]
    rows = client.get(f"/admin/v1/requests?api_key_id={key}").json()["requests"]
    assert len(rows) == 1 and rows[0]["api_key_id"] == key
