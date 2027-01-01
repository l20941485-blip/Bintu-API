from bintu.settings import Settings


def test_require_auth_defaults_true(monkeypatch):
    monkeypatch.delenv("REQUIRE_AUTH", raising=False)
    assert Settings.from_env().require_auth is True


def test_require_auth_field_default_is_true():
    assert Settings().require_auth is True


def test_require_auth_can_be_disabled_explicitly(monkeypatch):
    monkeypatch.setenv("REQUIRE_AUTH", "false")
    assert Settings.from_env().require_auth is False


def test_require_auth_disabled_emits_fail_open_warning(monkeypatch, caplog):
    monkeypatch.setenv("REQUIRE_AUTH", "false")
    with caplog.at_level("WARNING", logger="bintu.settings"):
        Settings.from_env()
    assert any("authentication is disabled" in record.getMessage() for record in caplog.records)


def test_api_docs_default_hidden_in_production(monkeypatch):
    monkeypatch.setenv("BINTU_ENV", "production")
    assert Settings.from_env().expose_api_docs is False


def test_api_docs_can_be_explicitly_enabled_in_production(monkeypatch):
    monkeypatch.setenv("BINTU_ENV", "production")
    monkeypatch.setenv("BINTU_EXPOSE_API_DOCS", "true")
    assert Settings.from_env().expose_api_docs is True
