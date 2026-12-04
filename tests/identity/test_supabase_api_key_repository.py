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
