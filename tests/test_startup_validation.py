import pytest

from bintu.settings import Settings
from main import create_app


def test_strict_startup_rejects_auth_without_key():
    with pytest.raises(RuntimeError):
        create_app(Settings(require_auth=True, api_key=""), strict_startup=True)


def test_strict_startup_rejects_wildcard_cors():
    with pytest.raises(RuntimeError):
        create_app(Settings(require_auth=False, cors_allowed_origins="*"), strict_startup=True)


def test_strict_startup_accepts_valid_config():
    create_app(Settings(require_auth=True, api_key="x"), strict_startup=True)
