from bintu_api.extraction.context import ContextResult
from bintu_api.extraction.response import build_mcp_envelope, build_rest_response


def _context(**overrides):
    base = {
        "mode": "scrape",
        "text": "Extracted content",
        "approx_tokens": 4,
        "html_tokens": 10,
        "token_method": "ceil(characters/4)",
        "limiting_factor": "none",
        "source_url": "https://example.com/original",
        "extracted_at": "2026-11-30T11:00:00+00:00",
        "fetched_at": "2026-11-30T12:00:00+00:00",
        "requested_url": "https://example.com/original",
        "cache_hit": True,
        "cache_layer": "persistent",
    }
    base.update(overrides)
    return ContextResult(**base)


def test_mcp_envelope_exposes_original_extracted_at():
    envelope = build_mcp_envelope(_context(), "https://example.com/original")

    assert envelope["extracted_at"] == "2026-11-30T11:00:00+00:00"
    assert envelope["fetched_at"] == "2026-11-30T12:00:00+00:00"
    assert envelope["requested_url"] == "https://example.com/original"


def test_rest_response_exposes_original_extracted_at():
    response = build_rest_response(_context(), "https://example.com/original")

    assert response["provenance"]["extracted_at"] == "2026-11-30T11:00:00+00:00"
    assert response["provenance"]["fetched_at"] == "2026-11-30T12:00:00+00:00"


def test_missing_extracted_at_is_omitted_from_rest_provenance():
    context = _context(extracted_at=None)

    envelope = build_mcp_envelope(context, "https://example.com/original")
    response = build_rest_response(context, "https://example.com/original")

    assert envelope["extracted_at"] is None
    assert "extracted_at" not in response["provenance"]
