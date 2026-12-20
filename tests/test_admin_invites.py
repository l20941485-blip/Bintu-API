import hashlib
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from bintu.api.routes.admin import admin_principal
from bintu.api.routes.admin_invites import router, verified_email

ORG = "11111111-1111-1111-1111-111111111111"
OTHER_ORG = "22222222-2222-2222-2222-222222222222"
INVITE_1 = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1"
INVITE_2 = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2"
INVITE_3 = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3"
INVITE_4 = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4"
TOKEN = "t" * 43


class FakeQuery:
    def __init__(self, client, rows):
        self.client = client
        self.source = rows
        self.rows = list(rows)
        self.op = "select"
        self.payload = None

    def select(self, *args, **kwargs):
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def update(self, values):
        self.op, self.payload = "update", values
        return self

    def eq(self, column, value):
        self.rows = [r for r in self.rows if r.get(column) == value]
        return self

    def gt(self, column, value):
        self.rows = [r for r in self.rows if r.get(column) > value]
        return self

    def order(self, column, desc=False):
        self.rows = sorted(self.rows, key=lambda r: r.get(column), reverse=desc)
        return self

    def execute(self):
        if self.op == "insert":
            if self.client.insert_error:
                raise self.client.insert_error
            row = {
                "id": INVITE_1,
                "expires_at": "2099-01-01T00:00:00+00:00",
                **self.payload,
            }
            self.source.append(row)
            return SimpleNamespace(data=[row])
        if self.op == "update":
            for row in self.rows:
                row.update(self.payload)
        return SimpleNamespace(data=self.rows)


class FakeRpc:
    def __init__(self, client, name, params):
        self.client, self.name, self.params = client, name, params

    def execute(self):
        self.client.rpc_calls.append((self.name, self.params))
        if self.name in self.client.rpc_errors:
            raise self.client.rpc_errors[self.name]
        return SimpleNamespace(data=self.client.rpc_data.get(self.name))


class FakeClient:
    def __init__(self, tables, rpc_data=None, rpc_errors=None, insert_error=None):
        self.tables = tables
        self.rpc_data = rpc_data or {}
        self.rpc_errors = rpc_errors or {}
        self.insert_error = insert_error
        self.rpc_calls = []

    def table(self, name):
        return FakeQuery(self, self.tables.setdefault(name, []))

    def rpc(self, name, params):
        return FakeRpc(self, name, params)


def make_client(tables=None, email="a@x.org", **kwargs):
    app = FastAPI()
    app.include_router(router)
    fake = FakeClient(tables if tables is not None else {}, **kwargs)
    app.state.supabase_client = fake
    app.dependency_overrides[verified_email] = lambda: email
    app.dependency_overrides[admin_principal] = lambda: SimpleNamespace(user_id="u1", identity_type="user", email=email)
    return TestClient(app), fake


def membership(role):
    return {"organization_members": [{"organization_id": ORG, "user_id": "u1", "role": role}]}


def test_create_organization_returns_owner_role():
    client, fake = make_client(rpc_data={"create_organization": "o9"})
    response = client.post("/admin/v1/organizations", json={"name": "  Lab  "})
    assert response.status_code == 201
    assert response.json() == {"id": "o9", "name": "Lab", "role": "owner"}
    assert fake.rpc_calls == [("create_organization", {"p_name": "Lab", "p_user_id": "u1"})]


def test_create_organization_limit_returns_409():
    client, _ = make_client(rpc_errors={"create_organization": RuntimeError("Organization limit reached")})
    response = client.post("/admin/v1/organizations", json={"name": "Lab"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "organization_limit"


def test_create_organization_rejects_blank_name():
    client, _ = make_client()
    assert client.post("/admin/v1/organizations", json={"name": "  "}).status_code == 422


def test_owner_creates_invite_and_only_hash_is_stored():
    client, fake = make_client(membership("owner"))
    response = client.post(
        f"/admin/v1/organizations/{ORG}/invites",
        json={"email": "New@Lab.org", "role": "member"},
    )
    body = response.json()
    stored = fake.tables["organization_invites"][0]
    assert response.status_code == 201
    assert body["email"] == "new@lab.org"
    assert stored["email"] == "new@lab.org"
    assert stored["token_hash"] == hashlib.sha256(body["token"].encode()).hexdigest()
    assert body["token"] not in stored.values()
    assert stored["invited_by"] == "u1"


def test_member_cannot_invite():
    client, _ = make_client(membership("member"))
    response = client.post(f"/admin/v1/organizations/{ORG}/invites", json={"email": "a@b.co"})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "insufficient_role"


def test_non_member_gets_404():
    client, _ = make_client({"organization_members": []})
    response = client.post(f"/admin/v1/organizations/{ORG}/invites", json={"email": "a@b.co"})
    assert response.status_code == 404


def test_invite_cannot_grant_owner():
    client, _ = make_client(membership("owner"))
    response = client.post(
        f"/admin/v1/organizations/{ORG}/invites",
        json={"email": "a@b.co", "role": "owner"},
    )
    assert response.status_code == 422


def test_duplicate_pending_invite_returns_409():
    client, _ = make_client(
        membership("admin"),
        insert_error=RuntimeError("duplicate key organization_invites_one_pending"),
    )
    response = client.post(f"/admin/v1/organizations/{ORG}/invites", json={"email": "a@b.co"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "invite_exists"


def test_list_shows_only_pending_unexpired_invites_for_this_org():
    base = {"organization_id": ORG, "email": "x@y.co", "role": "member"}
    tables = {
        **membership("owner"),
        "organization_invites": [
            {
                **base,
                "id": INVITE_1,
                "status": "pending",
                "expires_at": "2099-01-01T00:00:00+00:00",
                "created_at": "2026-12-02",
            },
            {
                **base,
                "id": INVITE_2,
                "status": "revoked",
                "expires_at": "2099-01-01T00:00:00+00:00",
                "created_at": "2026-12-03",
            },
            {
                **base,
                "id": INVITE_3,
                "status": "pending",
                "expires_at": "2000-01-01T00:00:00+00:00",
                "created_at": "2026-12-04",
            },
            {
                **base,
                "id": INVITE_4,
                "status": "pending",
                "organization_id": OTHER_ORG,
                "expires_at": "2099-01-01T00:00:00+00:00",
                "created_at": "2026-12-05",
            },
        ],
    }
    client, _ = make_client(tables)
    body = client.get(f"/admin/v1/organizations/{ORG}/invites").json()
    assert [i["id"] for i in body["invites"]] == [INVITE_1]


def test_revoke_marks_invite_revoked_and_unknown_is_404():
    tables = {
        **membership("owner"),
        "organization_invites": [{"id": INVITE_1, "organization_id": ORG, "status": "pending"}],
    }
    client, fake = make_client(tables)
    ok = client.delete(f"/admin/v1/organizations/{ORG}/invites/{INVITE_1}")
    assert ok.status_code == 204
    assert fake.tables["organization_invites"][0]["status"] == "revoked"
    again = client.delete(f"/admin/v1/organizations/{ORG}/invites/{INVITE_1}")
    assert again.status_code == 404


def test_accept_invite_joins_organization():
    client, fake = make_client(rpc_data={"accept_organization_invite": ORG})
    response = client.post("/admin/v1/invites/accept", json={"token": TOKEN})
    assert response.status_code == 200
    assert response.json() == {"organization_id": ORG}
    assert fake.rpc_calls == [
        (
            "accept_organization_invite",
            {
                "p_token_hash": hashlib.sha256(TOKEN.encode()).hexdigest(),
                "p_user_id": "u1",
                "p_email": "a@x.org",
            },
        )
    ]


def test_accept_invite_for_other_email_returns_403():
    client, _ = make_client(
        rpc_errors={"accept_organization_invite": RuntimeError("Invite was sent to a different email")}
    )
    response = client.post("/admin/v1/invites/accept", json={"token": TOKEN})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "invite_email_mismatch"


def test_accept_invalid_invite_returns_404():
    client, _ = make_client(rpc_errors={"accept_organization_invite": RuntimeError("Invite is invalid or expired")})
    response = client.post("/admin/v1/invites/accept", json={"token": TOKEN})
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "invite_invalid"


def test_accept_requires_a_verified_email():
    client, fake = make_client()

    def unverified():
        raise HTTPException(
            status_code=403,
            detail={"code": "email_not_verified", "message": "Verify your email."},
        )

    client.app.dependency_overrides[verified_email] = unverified
    response = client.post("/admin/v1/invites/accept", json={"token": TOKEN})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "email_not_verified"
    assert fake.rpc_calls == []
