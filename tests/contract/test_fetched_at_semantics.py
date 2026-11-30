from types import SimpleNamespace

from bintu_api.extraction.output import build_provenance


def _settings():
    return SimpleNamespace(cache_ttl_seconds=3600, service_version="test")


def _document():
    return SimpleNamespace(
        body=b"<html></html>",
        final_url="https://example.com/final",
        content_type="text/html",
        status=200,
        redirect_count=0,
        language="en",
    )


def test_fresh_extraction_populates_upstream_response_fields():
    provenance = build_provenance(
        "https://example.com/original",
        "Extracted content",
        _document(),
        "none",
        "request-1",
        _settings(),
        extracted_at="2026-01-01T00:00:00+00:00",
    )

    assert provenance.fetched_at
    assert provenance.final_url == "https://example.com/final"
    assert provenance.upstream_status == 200
    assert provenance.cache.hit is False


def test_cache_hit_preserves_extracted_at_and_uses_request_acquisition_time():
    extracted_at = "2026-01-01T00:00:00+00:00"

    provenance = build_provenance(
        "https://example.com/original",
        "Extracted content",
        _document(),
        "persistent",
        "request-1",
        _settings(),
        extracted_at=extracted_at,
    )

    assert provenance.fetched_at
    assert provenance.extracted_at == extracted_at
    assert provenance.cache.hit is True
    assert provenance.cache.layer == "persistent"
    assert provenance.final_url is None
    assert provenance.upstream_status is None
