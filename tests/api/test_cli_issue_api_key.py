"""CLI API key issuance scopes."""

from __future__ import annotations

from unittest.mock import AsyncMock, Mock, patch

import pytest

from bintu.api import cli

BASE = ["issue-api-key", "--user-id", "user-1", "--name", "ci"]


def test_scope_flag_is_repeatable() -> None:
    args = cli._build_parser().parse_args(
        [*BASE, "--scope", "knowledge:write", "--scope", "knowledge:read"]
    )
    assert args.scopes == ["knowledge:write", "knowledge:read"]


def test_no_scope_flag_means_scopeless() -> None:
    assert cli._build_parser().parse_args(BASE).scopes == []


def test_unknown_scope_is_rejected() -> None:
    with pytest.raises(SystemExit) as exc:
        cli._build_parser().parse_args([*BASE, "--scope", "admin:everything"])
    assert exc.value.code == 2


def test_issue_passes_scopes_to_service(capsys) -> None:
    settings = Mock(supabase_url="https://s.example", supabase_service_role_key="k")
    service = Mock()
    service.create_api_key = AsyncMock(
        return_value=Mock(api_key_id="key-1", secret="the-secret")
    )
    with (
        patch.object(cli.Settings, "from_env", return_value=settings),
        patch.object(cli, "create_supabase_client", AsyncMock(return_value=Mock())),
        patch.object(cli.StorageFactory, "api_keys"),
        patch.object(cli, "IdentityService", return_value=service),
    ):
        code = cli._issue_api_key("user-1", "ci", ("knowledge:write",))

    assert code == 0
    assert service.create_api_key.await_args.kwargs["scopes"] == ("knowledge:write",)
    assert "knowledge:write" in capsys.readouterr().out
