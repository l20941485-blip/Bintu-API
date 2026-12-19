from bintu.rag.citation_verification import verify_citation


def test_exact_source_span_matches_source_text():
    source = "Alpha heading\n\nThe supported claim is exact."
    result = verify_citation(
        citation_origin="exact_source_span",
        chunk_text="The supported claim is exact.",
        source_text=source,
        char_start=15,
        char_end=44,
        quote=source[15:44],
    )

    assert result.status == "verified_exact_source_span"
    assert result.citation_origin == "exact_source_span"
    assert result.exact_source_span is True
    assert result.verified_quote == "The supported claim is exact."


def test_exact_source_span_mismatch_downgrades_to_chunk_evidence():
    result = verify_citation(
        citation_origin="exact_source_span",
        chunk_text="The supported claim is exact.",
        source_text="Different source text.",
        char_start=0,
        char_end=10,
        quote="The supported claim is exact.",
    )

    assert result.status == "quote_mismatch"
    assert result.citation_origin == "chunk_evidence"
    assert result.exact_source_span is False
    assert result.verified_quote == "The supported claim is exact."


def test_exact_source_span_with_invalid_chunk_quote_is_omitted():
    result = verify_citation(
        citation_origin="exact_source_span",
        chunk_text="Different chunk text.",
        source_text="Different source text.",
        char_start=0,
        char_end=10,
        quote="The supported claim is exact.",
    )

    assert result.status == "quote_mismatch"
    assert result.verified_quote == ""
    assert result.exact_source_span is False


def test_missing_source_never_claims_exact_span():
    result = verify_citation(
        citation_origin="exact_source_span",
        chunk_text="Use an API key.",
        source_text=None,
        char_start=0,
        char_end=15,
        quote="Use an API key.",
    )

    assert result.status == "source_unavailable"
    assert result.citation_origin == "chunk_evidence"
    assert result.exact_source_span is False


def test_chunk_evidence_requires_quote_in_chunk():
    result = verify_citation(
        citation_origin="chunk_evidence",
        chunk_text="Use an API key.",
        source_text=None,
        char_start=None,
        char_end=None,
        quote="Use an API key.",
    )

    assert result.status == "verified_chunk_evidence"
    assert result.exact_source_span is False


def test_chunk_evidence_with_foreign_quote_is_rejected():
    result = verify_citation(
        citation_origin="chunk_evidence",
        chunk_text="Use an API key.",
        source_text=None,
        char_start=None,
        char_end=None,
        quote="Use a password.",
    )

    assert result.status == "quote_mismatch"
    assert result.verified_quote == ""


def test_bounded_excerpt_must_match_prefix():
    chunk = "Use an API key."
    result = verify_citation(
        citation_origin="bounded_excerpt",
        chunk_text=chunk,
        source_text=None,
        char_start=0,
        char_end=7,
        quote=chunk[:7],
    )

    assert result.status == "verified_bounded_excerpt"
    assert result.citation_origin == "bounded_excerpt"


def test_empty_quote_is_rejected():
    result = verify_citation(
        citation_origin="chunk_evidence",
        chunk_text="Use an API key.",
        source_text=None,
        char_start=None,
        char_end=None,
        quote="",
    )

    assert result.status == "quote_mismatch"
    assert result.verified_quote == ""
