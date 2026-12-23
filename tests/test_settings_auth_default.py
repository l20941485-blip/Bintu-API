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
