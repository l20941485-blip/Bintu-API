"""Tests for public documentation endpoint service access."""

from __future__ import annotations

import logging

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from bintu.security.auth import verify_docs_api_access
from bintu.settings import Settings


def _request(api_key: str | None = None) -> Request:
    headers = []
    if api_key is not None:
        headers.append((b"x-api-key", api_key.encode()))

    return Request(
        scope={
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": headers,
        }
    )


def test_missing_service_key_fails_closed_generic_401(monkeypatch, caplog):
    settings = Settings(api_key="")

    with caplog.at_level(logging.WARNING, logger="bintu.auth"):
        with pytest.raises(HTTPException) as caught:
            verify_docs_api_access(_request(), settings)

    assert caught.value.status_code == 401
    assert caught.value.detail["code"] == "invalid_api_key"
    assert "service_key_not_configured" in caplog.text


def test_invalid_service_key_is_rejected() -> None:
    settings = Settings(api_key="service-key")

    with pytest.raises(HTTPException) as caught:
        verify_docs_api_access(_request(api_key="wrong-key"), settings)

    assert caught.value.status_code == 401
    assert caught.value.detail["code"] == "invalid_api_key"


def test_valid_service_key_is_accepted() -> None:
    settings = Settings(api_key="service-key")

    verify_docs_api_access(_request(api_key="service-key"), settings)
