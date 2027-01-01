import asyncio

import httpx
import pytest

from bintu.api.routes import auth as auth_routes
from bintu.metering.enforcement import entitlement_fail_closed, quotas_enforced
from bintu.security.environment import env_flag, is_production
from bintu.settings import Settings

ENV_NAMES = (
    "RENDER",
    "BINTU_ENV",
    "BINTU_ENTITLEMENT_FAIL_MODE",
    "BINTU_ALLOW_OPEN_API",
    "BINTU_API_KEY",
    "REQUIRE_AUTH",
    "BINTU_ENFORCE_QUOTAS",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def test_env_flag_values(monkeypatch):
    for value in ("1", "true", "YES"):
        monkeypatch.setenv("BINTU_ALLOW_OPEN_API", value)
        assert env_flag("BINTU_ALLOW_OPEN_API") is True
    for value in ("0", "false", "", "no"):
        monkeypatch.setenv("BINTU_ALLOW_OPEN_API", value)
        assert env_flag("BINTU_ALLOW_OPEN_API") is False


def test_is_production_detection(monkeypatch):
    assert is_production() is False
    monkeypatch.setenv("RENDER", "true")
    assert is_production() is True
    monkeypatch.delenv("RENDER")
    monkeypatch.setenv("BINTU_ENV", "Production")
    assert is_production() is True


def test_fail_mode_defaults(monkeypatch):
    assert entitlement_fail_closed() is False
    monkeypatch.setenv("BINTU_ENV", "production")
    assert entitlement_fail_closed() is True


def test_fail_mode_explicit_values_win(monkeypatch):
    monkeypatch.setenv("BINTU_ENV", "production")
    monkeypatch.setenv("BINTU_ENTITLEMENT_FAIL_MODE", "open")
    assert entitlement_fail_closed() is False
    monkeypatch.delenv("BINTU_ENV")
    monkeypatch.setenv("BINTU_ENTITLEMENT_FAIL_MODE", "closed")
    assert entitlement_fail_closed() is True


def test_fail_mode_typo_is_closed_in_production(monkeypatch):
    monkeypatch.setenv("BINTU_ENV", "production")
    monkeypatch.setenv("BINTU_ENTITLEMENT_FAIL_MODE", "close")
    assert entitlement_fail_closed() is True


def test_quota_enforcement_defaults_on_in_production(monkeypatch):
    monkeypatch.setenv("BINTU_ENV", "production")
    assert quotas_enforced() is True


def test_quota_enforcement_explicit_false_wins(monkeypatch):
    monkeypatch.setenv("BINTU_ENV", "production")
    monkeypatch.setenv("BINTU_ENFORCE_QUOTAS", "false")
    assert quotas_enforced() is False


def _problems(monkeypatch, **env):
    monkeypatch.setenv("REQUIRE_AUTH", "false")
    monkeypatch.setenv("BINTU_API_KEY", "")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return Settings.from_env().startup_problems()


def test_open_api_in_production_is_a_startup_problem(monkeypatch):
    problems = _problems(monkeypatch, BINTU_ENV="production")
    assert any("API key is not configured in production" in p for p in problems)


def test_open_api_flag_false_does_not_disable_check(monkeypatch):
    problems = _problems(monkeypatch, BINTU_ENV="production", BINTU_ALLOW_OPEN_API="false")
    assert any("API key is not configured in production" in p for p in problems)


def test_open_api_flag_true_disables_check(monkeypatch):
    problems = _problems(monkeypatch, BINTU_ENV="production", BINTU_ALLOW_OPEN_API="true")
    assert not any("API key is not configured in production" in p for p in problems)


def test_open_api_outside_production_is_allowed(monkeypatch):
    problems = _problems(monkeypatch)
    assert not any("API key is not configured in production" in p for p in problems)


class _Response:
    def __init__(self, status_code):
        self.status_code = status_code


class _Client:
    def __init__(self, status_code=None, error=None):
        self._status_code = status_code
        self._error = error

    async def post(self, *args, **kwargs):
        if self._error:
            raise self._error
        return _Response(self._status_code)


def _sign_out(monkeypatch, client):
    monkeypatch.setattr(auth_routes, "_supabase_auth_config", lambda request: ("https://x.test", "anon"))
    monkeypatch.setattr(auth_routes, "_extract_bearer_token", lambda request: "token")
    monkeypatch.setattr(auth_routes, "_get_auth_client", lambda: client)
    return asyncio.run(auth_routes.sign_out(object()))


@pytest.mark.parametrize("status", [200, 204, 401])
def test_sign_out_success_statuses(monkeypatch, status):
    assert _sign_out(monkeypatch, _Client(status_code=status)) == {"signed_out": True}


def test_sign_out_server_error_reports_false(monkeypatch):
    assert _sign_out(monkeypatch, _Client(status_code=503)) == {"signed_out": False}


def test_sign_out_request_error_reports_false(monkeypatch):
    client = _Client(error=httpx.ConnectError("down"))
    assert _sign_out(monkeypatch, client) == {"signed_out": False}
