from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.api.routes.auth import _supabase_auth_config
from bintu.settings import Settings, resolve_auth_base_url


def _request(settings):
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=settings)))


def test_default_uses_supabase_auth_path():
    settings = Settings(supabase_url="https://x.supabase.co", supabase_anon_key="anon")
    assert resolve_auth_base_url(settings) == "https://x.supabase.co/auth/v1"
    assert _supabase_auth_config(_request(settings)) == ("https://x.supabase.co/auth/v1", "anon")


def test_override_wins_and_needs_no_anon_key():
    settings = Settings(auth_url="http://gotrue:9999")
    assert resolve_auth_base_url(settings) == "http://gotrue:9999"
    assert _supabase_auth_config(_request(settings)) == ("http://gotrue:9999", "")


def test_unconfigured_returns_empty_and_routes_reject():
    settings = Settings()
    assert resolve_auth_base_url(settings) == ""
    with pytest.raises(HTTPException):
        _supabase_auth_config(_request(settings))


def test_hosted_without_anon_key_is_rejected():
    settings = Settings(supabase_url="https://x.supabase.co")
    with pytest.raises(HTTPException):
        _supabase_auth_config(_request(settings))
