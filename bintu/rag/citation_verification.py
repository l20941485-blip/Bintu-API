from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


CitationStatus = Literal[
    "verified_exact_source_span",
    "verified_chunk_evidence",
    "verified_bounded_excerpt",
    "invalid_offsets",
    "quote_mismatch",
    "source_unavailable",
]

CitationOrigin = Literal[
    "exact_source_span",
    "chunk_evidence",
    "bounded_excerpt",
]


@dataclass(frozen=True)
class CitationVerification:
    """The verified result for one candidate citation."""

    verified_quote: str
    status: CitationStatus
    citation_origin: CitationOrigin
    exact_source_span: bool


def _valid_offsets(
    text: str,
    char_start: int | None,
    char_end: int | None,
) -> bool:
    return (
        isinstance(char_start, int)
        and isinstance(char_end, int)
        and char_start >= 0
        and char_end > char_start
        and char_end <= len(text)
    )


def verify_citation(
    *,
    citation_origin: str,
    chunk_text: str,
    source_text: str | None,
    char_start: int | None,
    char_end: int | None,
    quote: str,
) -> CitationVerification:
    """Verify a citation without silently strengthening its provenance claim.

    An ``exact_source_span`` citation is retained only when the stored quote
    exactly matches the requested slice of the revision source text. If it
    cannot be verified, the citation is downgraded to chunk evidence only when
    the quote is still contained in the retrieved chunk; otherwise it is
    rejected.
    """
    if not quote:
        return CitationVerification(
            verified_quote="",
            status="quote_mismatch",
            citation_origin="chunk_evidence",
            exact_source_span=False,
        )

    if citation_origin == "exact_source_span":
        if source_text is None:
            status: CitationStatus = "source_unavailable"
        elif not _valid_offsets(source_text, char_start, char_end):
            status = "invalid_offsets"
        elif source_text[char_start:char_end] == quote:
            return CitationVerification(
                verified_quote=quote,
                status="verified_exact_source_span",
                citation_origin="exact_source_span",
                exact_source_span=True,
            )
        else:
            status = "quote_mismatch"

        if quote in chunk_text:
            return CitationVerification(
                verified_quote=quote,
                status=status,
                citation_origin="chunk_evidence",
                exact_source_span=False,
            )

        return CitationVerification(
            verified_quote="",
            status=status,
            citation_origin="chunk_evidence",
            exact_source_span=False,
        )

    if citation_origin == "bounded_excerpt":
        if not _valid_offsets(chunk_text, char_start, char_end):
            return CitationVerification(
                verified_quote="",
                status="invalid_offsets",
                citation_origin="chunk_evidence",
                exact_source_span=False,
            )

        expected_quote = chunk_text[char_start:char_end]
        if quote == expected_quote:
            return CitationVerification(
                verified_quote=quote,
                status="verified_bounded_excerpt",
                citation_origin="bounded_excerpt",
                exact_source_span=False,
            )

        return CitationVerification(
            verified_quote="",
            status="quote_mismatch",
            citation_origin="chunk_evidence",
            exact_source_span=False,
        )

    if quote in chunk_text:
        return CitationVerification(
            verified_quote=quote,
            status="verified_chunk_evidence",
            citation_origin="chunk_evidence",
            exact_source_span=False,
        )

    return CitationVerification(
        verified_quote="",
        status="quote_mismatch",
        citation_origin="chunk_evidence",
        exact_source_span=False,
    )
