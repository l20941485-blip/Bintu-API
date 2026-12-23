import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.security import auth

SETTINGS = SimpleNamespace(supabase_url="https://x.supabase.co", supabase_anon_key="anon")


def _request(token="tok"):
    return SimpleNamespace(headers={"Authorization": f"Bearer {token}"})


class _Response:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.body[:size]


def _patch(monkeypatch, payload):
    seen = {}

    def fake_urlopen(request, timeout):
        seen["request"] = request
        return _Response(payload)

    monkeypatch.setattr(auth, "urlopen", fake_urlopen)
    return seen


def test_returns_confirmed_email_and_forwards_the_session(monkeypatch):
    seen = _patch(
        monkeypatch,
        {"id": "u1", "email": "a@lab.org", "email_confirmed_at": "2026-12-01T00:00:00Z"},
    )
    assert auth.verify_supabase_email(_request(), SETTINGS) == "a@lab.org"
    assert seen["request"].full_url == "https://x.supabase.co/auth/v1/user"
    assert seen["request"].get_header("Authorization") == "Bearer tok"


def test_unconfirmed_email_is_rejected(monkeypatch):
    _patch(monkeypatch, {"id": "u1", "email": "a@lab.org", "email_confirmed_at": None})
    with pytest.raises(HTTPException) as caught:
        auth.verify_supabase_email(_request(), SETTINGS)
    assert caught.value.status_code == 403
    assert caught.value.detail["code"] == "email_not_verified"


def test_lookup_failure_returns_503(monkeypatch):
    def broken(request, timeout):
        raise OSError("network down")

    monkeypatch.setattr(auth, "urlopen", broken)
    with pytest.raises(HTTPException) as caught:
        auth.verify_supabase_email(_request(), SETTINGS)
    assert caught.value.status_code == 503


# ---------------------------------------------------------------------------
# Token format validation (shared with verify_supabase_user)
# ---------------------------------------------------------------------------


def test_is_valid_bearer_token_accepts_printable_ascii():
    assert auth._is_valid_bearer_token("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9") is True


@pytest.mark.parametrize(
    "token",
    [
        "",                                  # empty
        " ",                                 # space only (below printable minimum for the char itself)
        "a" * 8193,                          # over the length limit
        "tok\x7f",                           # DEL char
        "tok\x1f",                           # control char
        "tok\u00e9",                         # non-ascii
    ],
)
def test_is_valid_bearer_token_rejects_malformed(token):
    assert auth._is_valid_bearer_token(token) is False


def test_verify_supabase_email_rejects_invalid_token_without_calling_upstream(monkeypatch):
    calls = []
    monkeypatch.setattr(auth, "_bearer_challenge_header", lambda *args, **kwargs: "Bearer")

    def never(request, timeout):
        calls.append(request)
        raise AssertionError("upstream must not be called for an invalid token")

    monkeypatch.setattr(auth, "urlopen", never)

    for token in ("", "a" * 8193, "tok\u00e9"):
        with pytest.raises(HTTPException) as caught:
            auth.verify_supabase_email(_request(token), SETTINGS)
        assert caught.value.status_code == 401
        assert caught.value.detail["code"] == "invalid_session"

    assert calls == []


def test_verify_supabase_email_rejects_non_bearer_scheme(monkeypatch):
    calls = []
    monkeypatch.setattr(auth, "_bearer_challenge_header", lambda *args, **kwargs: "Bearer")

    def never(request, timeout):
        calls.append(request)
        raise AssertionError("upstream must not be called for a non-bearer scheme")

    monkeypatch.setattr(auth, "urlopen", never)

    req = SimpleNamespace(headers={"Authorization": "Basic abc123"})
    with pytest.raises(HTTPException) as caught:
        auth.verify_supabase_email(req, SETTINGS)
    assert caught.value.status_code == 401
    assert calls == []
