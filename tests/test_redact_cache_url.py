import pytest

from bintu.security.credentials import has_credential_params, redact_cache_url

PRESIGNED = (
    "https://b.s3.amazonaws.com/f.pdf?X-Amz-Algorithm=AWS4-HMAC-SHA256"
    "&X-Amz-Credential=AKIAEXAMPLE%2F20261228&X-Amz-Date=20261228T000000Z"
    "&X-Amz-Signature=deadbeef"
)


def test_presigned_s3_url_is_redacted():
    out = redact_cache_url(PRESIGNED)
    assert "AKIAEXAMPLE" not in out
    assert "deadbeef" not in out
    assert "REDACTED" in out
    assert "b.s3.amazonaws.com/f.pdf" in out


@pytest.mark.parametrize(
    "param",
    ["api_key", "apikey", "access_key", "AWSAccessKeyId", "client_secret",
     "signature", "sig", "refresh_token", "X-Goog-Signature"],
)
def test_sensitive_names_are_redacted(param):
    out = redact_cache_url(f"https://x.test/p?{param}=supersecret&page=2")
    assert "supersecret" not in out
    assert "page=2" in out


def test_harmless_params_survive():
    out = redact_cache_url("https://x.test/search?q=hello&keyword=cats&page=2")
    assert "q=hello" in out and "keyword=cats" in out and "page=2" in out


def test_url_without_query_is_unchanged():
    assert redact_cache_url("https://x.test/a/b") == "https://x.test/a/b"


def test_fragment_credentials_are_redacted():
    out = redact_cache_url("https://x.test/cb#access_token=abc123&state=ok")
    assert "abc123" not in out
    assert "state=ok" in out


def test_plain_fragment_is_unchanged():
    assert redact_cache_url("https://x.test/doc#section-2") == "https://x.test/doc#section-2"


def test_has_credential_params_matches_fragments_of_names():
    assert has_credential_params("https://x.test/?X-Amz-Signature=abc")
    assert not has_credential_params("https://x.test/?keyword=cats")
