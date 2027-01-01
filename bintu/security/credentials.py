"""Credential detection for URLs and request metadata.

This module owns privacy-sensitive credential detection so REST and MCP
surfaces share one implementation without duplicating logic.
"""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

CREDENTIAL_QUERY_PARAMS = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "auth",
        "auth_token",
        "authorization",
        "client_secret",
        "credential",
        "id_token",
        "jsessionid",
        "key",
        "oauth_token",
        "password",
        "phpsessid",
        "refresh_token",
        "secret",
        "session",
        "sessionid",
        "sid",
        "sig",
        "signature",
        "token",
    }
)

_CREDENTIAL_CONTAINS = (
    "token",
    "secret",
    "passw",
    "signature",
    "credential",
    "x-amz-",
    "x-goog-sig",
    "api_key",
    "apikey",
    "api-key",
    "access_key",
    "accesskey",
)


def _is_sensitive_name(name: str) -> bool:
    lowered = name.strip().lower()
    if lowered in CREDENTIAL_QUERY_PARAMS:
        return True
    return any(part in lowered for part in _CREDENTIAL_CONTAINS)


def has_credential_params(url: str) -> bool:
    """True when the query string carries a credential-like parameter."""
    try:
        pairs = parse_qsl(urlsplit(url).query, keep_blank_values=True)
    except ValueError:
        return False
    return any(_is_sensitive_name(name) for name, _ in pairs)


def redact_cache_url(url: str) -> str:
    parsed = urlsplit(url)
    try:
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
    except ValueError:
        pairs = []
    redacted_pairs = [
        (name, "[REDACTED]" if _is_sensitive_name(name) else value) for name, value in pairs
    ]
    query = urlencode(redacted_pairs)
    fragment = parsed.fragment
    if "=" in fragment:
        try:
            frag_pairs = parse_qsl(fragment, keep_blank_values=True)
            if frag_pairs:
                redacted_frag = [
                    (n, "[REDACTED]" if _is_sensitive_name(n) else v) for n, v in frag_pairs
                ]
                fragment = urlencode(redacted_frag)
        except ValueError:
            pass
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, fragment))
