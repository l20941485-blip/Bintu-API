from typing import ClassVar

import pytest

from bintu.api import cli


class _FakeService:
    revoked = True
    calls: ClassVar[list[tuple[str, str]]] = []

    def __init__(self, repository: object) -> None:
        pass

    async def revoke_api_key(self, *, user_id: str, api_key_id: str) -> bool:
        type(self).calls.append((user_id, api_key_id))
        return type(self).revoked


@pytest.fixture
def configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-role")
    async def _fake_client(settings):
        return object()

    monkeypatch.setattr(cli, "create_supabase_client", _fake_client)
    monkeypatch.setattr(cli, "IdentityService", _FakeService)
    _FakeService.calls = []
    _FakeService.revoked = True


ARGS = ["revoke-api-key", "--user-id", "u-1", "--api-key-id", "k-1"]


def test_revoke_api_key_succeeds(configured: None, capsys) -> None:
    assert cli.main(ARGS) == 0
    assert _FakeService.calls == [("u-1", "k-1")]
    assert "revoked: k-1" in capsys.readouterr().out


def test_revoke_unknown_or_already_revoked_key_fails(
    configured: None, capsys
) -> None:
    _FakeService.revoked = False
    assert cli.main(ARGS) == 1
    assert "No active API key" in capsys.readouterr().err


def test_revoke_requires_supabase_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.delenv("BINTU_DATABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    assert cli.main(ARGS) == 2
    assert "must be configured" in capsys.readouterr().err


def test_revoke_works_with_only_database_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.setenv("BINTU_DATABASE_URL", "postgresql://u:p@localhost/db")

    async def _fake_client(settings):
        return object()

    monkeypatch.setattr(cli, "create_supabase_client", _fake_client)
    monkeypatch.setattr(cli, "IdentityService", _FakeService)
    _FakeService.calls = []
    _FakeService.revoked = True
    assert cli.main(ARGS) == 0
