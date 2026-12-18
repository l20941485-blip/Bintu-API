"""Bibliographic metadata (authors, year, DOI, container) for citation export."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

MAX_AUTHORS = 50
MAX_FIELD_CHARS = 200

_DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.IGNORECASE)
_YEAR_RE = re.compile(r"(?<!\d)(1[5-9]\d{2}|20\d{2})(?!\d)")
_AUTHOR_SPLIT_RE = re.compile(r"\s*(?:;|\n|\band\b|&)\s*", re.IGNORECASE)
_TRAILING_PUNCT = ".,;:)]}'\""


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _compact(**fields: Any) -> dict[str, Any]:
    return {key: value for key, value in fields.items() if value not in (None, "", [], ())}


def find_doi(text: str | None) -> str | None:
    """Return the first DOI in ``text``, lower-cased, without trailing punctuation."""
    if not text:
        return None
    match = _DOI_RE.search(text)
    if match is None:
        return None
    return match.group(1).rstrip(_TRAILING_PUNCT).lower() or None


def split_authors(raw: str | Sequence[str] | None) -> list[str]:
    """Split author strings on ';', newlines, 'and' and '&'. Commas are never split."""
    if raw is None:
        return []
    parts = [raw] if isinstance(raw, str) else list(raw)
    names: list[str] = []
    for part in parts:
        for piece in _AUTHOR_SPLIT_RE.split(str(part or "")):
            name = _clean(piece)[:MAX_FIELD_CHARS]
            if name and name not in names:
                names.append(name)
    return names[:MAX_AUTHORS]


def find_year(value: Any) -> int | None:
    """Return a plausible publication year from a date or free-form string."""
    if isinstance(value, date):
        year = value.year
    else:
        match = _YEAR_RE.search(str(value or ""))
        if match is None:
            return None
        year = int(match.group(1))
    return year if 1500 <= year <= date.today().year + 1 else None


def _first(meta: Mapping[str, Sequence[str]], *names: str) -> str:
    for name in names:
        for value in meta.get(name, ()):
            cleaned = _clean(value)
            if cleaned:
                return cleaned
    return ""


def from_html_meta(meta: Mapping[str, Sequence[str]]) -> dict[str, Any]:
    """Build metadata from scholarly <meta> tags (name -> list of values)."""
    lowered = {str(key).lower(): list(values) for key, values in meta.items()}
    authors = split_authors(
        lowered.get("citation_author") or lowered.get("dc.creator") or lowered.get("author")
    )
    year = find_year(
        _first(
            lowered,
            "citation_publication_date",
            "citation_date",
            "citation_online_date",
            "dc.date",
            "article:published_time",
        )
    )
    doi = find_doi(_first(lowered, "citation_doi", "dc.identifier"))
    container = _first(
        lowered, "citation_journal_title", "citation_conference_title", "citation_book_title"
    )[:MAX_FIELD_CHARS]
    title = _first(lowered, "citation_title", "dc.title")[:300]
    return _compact(
        authors=authors, year=year, doi=doi, container=container, title=title
    )


def from_pdf(info_author: Any, first_page_text: str | None) -> dict[str, Any]:
    """Build metadata for a PDF. Year is omitted: PDF dates are file dates, not publication dates."""
    authors = split_authors(str(info_author) if info_author else None)
    return _compact(authors=authors, doi=find_doi(first_page_text))
