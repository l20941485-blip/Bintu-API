from bintu.settings import Settings


def test_require_auth_defaults_true(monkeypatch):
    monkeypatch.delenv("REQUIRE_AUTH", raising=False)
    assert Settings.from_env().require_auth is True


def test_require_auth_can_be_disabled_explicitly(monkeypatch):
    monkeypatch.setenv("REQUIRE_AUTH", "false")
    assert Settings.from_env().require_auth is False
