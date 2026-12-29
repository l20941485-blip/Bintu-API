"""Wiring tests for the Postgres client adapter (no database, no psycopg import)."""

from __future__ import annotations

from fastapi.testclient import TestClient

import main
from bintu.settings import Settings
from bintu.storage.postgres import PostgresClient


def test_database_url_unset_uses_supabase_path(monkeypatch):
    """With BINTU_DATABASE_URL unset, the existing Supabase factory is used."""

    class _SupabaseClient:
        pass

    sentinel = _SupabaseClient()

    async def _factory(settings):
        return sentinel

    monkeypatch.setattr("main.create_supabase_client", _factory)

    app = main.create_app(Settings(api_key="test-key", require_auth=False))
    with TestClient(app):
        assert app.state.supabase_client is sentinel


def test_database_url_set_uses_postgres_client(monkeypatch):
    """With BINTU_DATABASE_URL set, app.state.supabase_client is a PostgresClient."""

    async def _noop_schema(client):
        return {}

    monkeypatch.setattr("main.verify_scrape_cache_schema", _noop_schema)

    settings = Settings(
        api_key="test-key",
        require_auth=False,
        database_url="postgresql://bintu:bintu@localhost:5432/bintu_standalone",
    )
    app = main.create_app(settings)
    with TestClient(app):
        assert isinstance(app.state.supabase_client, PostgresClient)


def test_shutdown_closes_postgres_client(monkeypatch):
    """Shutdown awaits close() on a PostgresClient."""

    closed = []

    async def _close(self):
        closed.append(True)

    monkeypatch.setattr(PostgresClient, "close", _close)

    async def _noop_schema(client):
        return {}

    monkeypatch.setattr("main.verify_scrape_cache_schema", _noop_schema)

    settings = Settings(
        api_key="test-key",
        require_auth=False,
        database_url="postgresql://bintu:bintu@localhost:5432/bintu_standalone",
    )
    app = main.create_app(settings)
    with TestClient(app):
        pass
    assert closed == [True]


def test_supabase_close_still_invoked_and_postgres_closed(monkeypatch):
    """close_supabase_client behavior is unchanged; PostgresClient.close also runs."""

    supabase_calls = []
    postgres_calls = []

    async def _fake_close(client):
        supabase_calls.append("supabase")

    monkeypatch.setattr("main.close_supabase_client", _fake_close)

    async def _close(self):
        postgres_calls.append(True)

    monkeypatch.setattr(PostgresClient, "close", _close)

    async def _noop_schema(client):
        return {}

    monkeypatch.setattr("main.verify_scrape_cache_schema", _noop_schema)

    settings = Settings(
        api_key="test-key",
        require_auth=False,
        database_url="postgresql://bintu:bintu@localhost:5432/bintu_standalone",
    )
    app = main.create_app(settings)
    with TestClient(app):
        pass
    assert supabase_calls == ["supabase"]
    assert postgres_calls == [True]


def test_database_pool_max_default_and_invalid(monkeypatch):
    """BINTU_DATABASE_POOL_MAX defaults to 10 and falls back on invalid input."""

    base = {
        "BINTU_API_KEY": "",
        "SUPABASE_URL": "",
        "SUPABASE_ANON_KEY": "",
        "SUPABASE_SERVICE_ROLE_KEY": "",
    }

    def _from_env(environ):
        with monkeypatch.context() as m:
            for key, value in {**base, **environ}.items():
                if value is None:
                    m.delenv(key, raising=False)
                else:
                    m.setenv(key, value)
            return Settings.from_env()

    assert _from_env({}).database_pool_max == 10
    assert _from_env({"BINTU_DATABASE_POOL_MAX": "20"}).database_pool_max == 20
    assert _from_env({"BINTU_DATABASE_POOL_MAX": "not-a-number"}).database_pool_max == 10
    assert _from_env({"BINTU_DATABASE_POOL_MAX": "0"}).database_pool_max == 10
