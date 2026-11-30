from types import SimpleNamespace

from bintu_api.extraction.output import build_provenance


def _settings():
    return SimpleNamespace(cache_ttl_seconds=3600)


def _document():
    return SimpleNamespace(
        body=b"<html></html>",
        final_url="https://example.com/final",
        content_type="text/html",
        status=200,
        redirect_count=0,
        language="en",
    )


def test_persistent_cache_hit_preserves_original_extracted_at():
    provenance = build_provenance(
        "https://example.com/original",
        "Extracted content",
        _document(),
        "persistent",
        "request-1",
        _settings(),
        extracted_at="2026-11-30T11:00:00+00:00",
    )

    assert provenance.extracted_at == "2026-11-30T11:00:00+00:00"
    assert provenance.fetched_at
    assert provenance.cache is not None
    assert provenance.cache.hit is True
    assert provenance.cache.layer == "persistent"


def test_fresh_extraction_exposes_extracted_at():
    provenance = build_provenance(
        "https://example.com/original",
        "Extracted content",
        _document(),
        "none",
        "request-1",
        _settings(),
        extracted_at="2026-11-30T12:00:00+00:00",
    )

    assert provenance.extracted_at == "2026-11-30T12:00:00+00:00"
    assert provenance.fetched_at
    assert provenance.cache is not None
    assert provenance.cache.hit is False
    assert provenance.cache.layer == "none"


def test_missing_extracted_at_remains_none():
    provenance = build_provenance(
        "https://example.com/original",
        "Extracted content",
        _document(),
        "persistent",
        "request-1",
        _settings(),
    )

    assert provenance.extracted_at is None
