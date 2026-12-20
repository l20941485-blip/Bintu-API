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
