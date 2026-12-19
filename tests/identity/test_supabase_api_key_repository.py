import asyncio
from unittest.mock import AsyncMock, MagicMock

from bintu.identity.supabase import SupabaseAPIKeyRepository


def test_find_api_key_returns_none_when_maybe_single_returns_none():
    client = MagicMock()
    builder = (
        client.table.return_value.select.return_value.eq.return_value
        .is_.return_value.maybe_single.return_value
    )
    builder.execute = AsyncMock(return_value=None)

    repository = SupabaseAPIKeyRepository(client)

    result = asyncio.run(repository.find_api_key(key_hash="test-hash"))

    assert result is None


def test_list_api_keys_returns_non_secret_metadata():
    client = MagicMock()
    builder = (
        client.table.return_value.select.return_value.eq.return_value
        .order.return_value
    )
    builder.execute = AsyncMock(
        return_value=MagicMock(
            data=[
                {
                    "id": "key-id",
                    "name": "MCPize access",
                    "scopes": [],
                    "created_at": "2026-12-04T00:00:00+00:00",
                    "revoked_at": None,
                }
            ]
        )
    )

    repository = SupabaseAPIKeyRepository(client)

    result = asyncio.run(repository.list_api_keys(user_id="user-id"))

    assert result[0]["id"] == "key-id"
    assert "key_hash" not in result[0]
    assert "secret" not in result[0]


def test_revoke_api_key_sets_revoked_at():
    client = MagicMock()
    builder = (
        client.table.return_value.update.return_value.eq.return_value
        .eq.return_value.is_.return_value
    )
    builder.execute = AsyncMock(
        return_value=MagicMock(data=[{"id": "key-id"}])
    )

    repository = SupabaseAPIKeyRepository(client)

    revoked = asyncio.run(
        repository.revoke_api_key(
            user_id="user-id",
            api_key_id="key-id",
        )
    )

    assert revoked is True
    client.table.assert_called_once_with("api_keys")


def test_revoke_api_key_is_idempotent_when_already_revoked():
    client = MagicMock()
    builder = (
        client.table.return_value.update.return_value.eq.return_value
        .eq.return_value.is_.return_value
    )
    builder.execute = AsyncMock(return_value=MagicMock(data=[]))

    repository = SupabaseAPIKeyRepository(client)

    revoked = asyncio.run(
        repository.revoke_api_key(
            user_id="user-id",
            api_key_id="key-id",
        )
    )

    assert revoked is False
