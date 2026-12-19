"""Shared markdown/text cleanup and documentation-noise removal.

This module owns small, pure text transformations used by both the scraper
and extraction-quality layers. It never performs network access or owns
business policy.
"""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit

from bintu.extraction.fences import (
    fence_blocks,
    fence_protected_flags,
)

_CLOSE_UP = re.compile(r"\s+([,.;:!?)\]])(?![\w/])")


def close_up_punctuation(line: str) -> str:
    """Close up whitespace before closing punctuation without damaging filenames or code."""
    return _CLOSE_UP.sub(r"\1", line)


def drop_empty_fences(text: str) -> str:
    """Remove fenced blocks that contain no body."""
    lines = text.split("\n")
    dropped: set[int] = set()
    for start, end in fence_blocks(lines):
        if end == start + 1:
            dropped.update((start, end))
    return "\n".join(line for index, line in enumerate(lines) if index not in dropped)


NOISE_LINE_PATTERNS = [
    re.compile(r"^list \d+ of \d+$", re.IGNORECASE),
    re.compile(r"^(?:slide|item|page) \d+ of \d+$", re.IGNORECASE),
    re.compile(r"^skip to (?:main )?content$", re.IGNORECASE),
    re.compile(r"may contain flashing|photosensitiv", re.IGNORECASE),
    re.compile(
        r"^(?:last\s+)?updated(?:\s*(?:on|:)?\s*(?:[\d/-]{6,}|\w+\s+\d{1,2},?\s+\d{2,4})?)?$",
        re.IGNORECASE,
    ),
    re.compile(r"^\u0627\u0644\u0645\u062d\u062a\u0648\u0649 \u0627\u0644\u0631\u0626\u064a\u0633\u064a$"),
    re.compile(r"^\u0642\u062f \u064a\u062d\u062a\u0648\u064a \u0647\u0630\u0627 \u0627\u0644\u0641\u064a\u062f\u064a\u0648"),
]


def strip_noise_lines(text: str) -> str:
    """Remove known carousel counters, skip links, and video warnings."""
    kept = [
        line for line in text.split("\n") if not any(pattern.search(line.strip()) for pattern in NOISE_LINE_PATTERNS)
    ]
    return "\n".join(kept)

_BOILERPLATE_CANDIDATE_RE = re.compile(r"^[^#>|*\-\d\s].{0,80}$")


def suppress_boilerplate_lines(
    text: str,
    *,
    min_occurrences: int = 3,
) -> tuple[str, int]:
    """Remove short standalone labels repeated across a document.

    This is intentionally conservative: it only removes non-heading,
    non-list, non-table, non-footnote lines of at most 80 characters that
    occur at least min_occurrences times. Fence markers and the lines inside
    fenced code blocks are never counted or removed. Unique navigation
    entries, reference lists, URLs, and meaningful prose are preserved.
    """
    lines = text.split("\n")
    protected = fence_protected_flags(lines)
    counts: dict[str, int] = {}

    for line, is_protected in zip(lines, protected, strict=True):
        if is_protected:
            continue
        candidate = line.strip()
        if not candidate or len(candidate) > 80:
            continue
        if _BOILERPLATE_CANDIDATE_RE.fullmatch(candidate) is None:
            continue
        counts[candidate] = counts.get(candidate, 0) + 1

    repeated = {
        candidate
        for candidate, count in counts.items()
        if count >= min_occurrences
    }

    if not repeated:
        return text, 0

    kept: list[str] = []
    removed = 0

    for line, is_protected in zip(lines, protected, strict=True):
        if not is_protected and line.strip() in repeated:
            removed += 1
            continue
        kept.append(line)

    return "\n".join(kept), removed

_INLINE_HEADING_RE = re.compile(r"(?<=[.!?)\]\u201d\"']) +(?=#{1,6} \S)")


_MOJIBAKE_TOKEN_RE = re.compile(r"(?:â.{1,2}|Ã..{0,1}|Â..{0,1})")


def _repair_mojibake(text: str) -> str:
    """Repair UTF-8-as-CP1252/Latin-1 mojibake tokens in prose without altering normal text."""
    if "â" not in text and "Ã" not in text and "Â" not in text:
        return text

    def _fix_match(match: re.Match[str]) -> str:
        token = match.group(0)
        for length in range(len(token), 1, -1):
            candidate = token[:length]
            for encoding in ("cp1252", "latin-1"):
                try:
                    fixed = candidate.encode(encoding).decode("utf-8")
                except UnicodeError:
                    continue
                if fixed != candidate and "\ufffd" not in fixed:
                    return fixed + token[length:]
        return token

    return _MOJIBAKE_TOKEN_RE.sub(_fix_match, text)


def normalize_markdown(text: str) -> str:
    """Place glued Markdown headings on their own line without altering code."""
    lines = text.split("\n")
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line) + 1)
    parts: list[str] = []
    cursor = 0
    for first, last in fence_blocks(lines):
        begin, end = starts[first], starts[last] + len(lines[last])
        parts.extend([text[cursor:begin], text[begin:end]])
        cursor = end
    parts.append(text[cursor:])

    for index in range(0, len(parts), 2):
        part = _INLINE_HEADING_RE.sub("\n", parts[index])
        part = re.sub(r"[ \t]+\n", "\n", part)
        part = _repair_mojibake(part)
        parts[index] = re.sub(r"\n{3,}", "\n\n", part)

    return "".join(parts).strip()

_DOT = "\u2024"

_PROTECT_RE = re.compile(
    r"https?://[^\s)]+"
    r"|\b(?:[A-Za-z0-9-]+\.)+(?:[A-Za-z]{2,})\b"
    r"|\b(?:[A-Z][a-z]?\.){1,3}"
    r"|\b(?:Mr|Mrs|Ms|Dr|Prof|St|vs|etc|No|Fig)\."
)


def split_sentences(text: str) -> list[str]:
    """Split sentences without breaking URLs, domains, or abbreviations."""
    protected = _PROTECT_RE.sub(
        lambda match: match.group(0).replace(".", _DOT),
        text,
    )

    parts = re.split(
        r"(?<=[.!?])\s+(?=[\"\u201c\u2018(\[]?[A-Z0-9#\u0600-\u06FF])",
        protected,
    )

    return [part.replace(_DOT, ".").strip() for part in parts if part.strip()]

PERMALINK_SELECTOR = ", ".join(
    [
        "a.headerlink",  # Sphinx, MkDocs
        "a.header-anchor",  # VuePress / VitePress
        "a.anchor",  # GitHub-style
        "a.anchorjs-link",
        "a.hash-link",  # Docusaurus
        "a.permalink",
        "a.heading-anchor",
        "a.direct-link",
        "a[class*='permalink']",
        "a[class*='headerlink']",
        "a[aria-label='Permalink']",
        "a[title*='ermalink']",
        "a[title*='Link to this']",
    ]
)

_PERMALINK_GLYPHS = {
    "\u00b6",
    "#",
    "\u00a7",
    "\U0001f517",
    "\u00a4",
}  # pilcrow, hash, section, link emoji
_HEADINGISH = ["h1", "h2", "h3", "h4", "h5", "h6", "dt", "caption", "summary"]

_ZERO_WIDTH = "\u200b\u200c\u200d\u2060\ufeff"


def _is_permalink_text(text: str) -> bool:
    text = text.strip(_ZERO_WIDTH + " \t\r\n")
    if not text:
        return True
    if text in _PERMALINK_GLYPHS:
        return True
    return len(text) == 1 and unicodedata.category(text) == "Co"


def strip_permalinks(soup) -> int:
    """Remove permalink anchors. Returns how many were removed.

    Class-based rules cover the common doc generators; the generic rule removes
    an anchor whose whole text is a permalink glyph, points inside the page, and
    sits in a heading / definition term / caption.
    """
    removed = 0
    for anchor in soup.select(PERMALINK_SELECTOR):
        if anchor.find_parent(["pre", "code"]):
            continue
        label = anchor.get_text(strip=True)
        if not _is_permalink_text(label):
            anchor.unwrap()
        else:
            anchor.decompose()
        removed += 1
    for anchor in soup.find_all("a", href=True):
        if (
            anchor.find_parent(["pre", "code"]) is None
            and _is_permalink_text(anchor.get_text())
            and anchor["href"].strip().startswith("#")
            and anchor.find_parent(_HEADINGISH) is not None
        ):
            anchor.decompose()
            removed += 1
    return removed


def _norm(text: str) -> str:
    text = re.sub(r"[\u00b6#\u00a7]", " ", text.casefold())
    return re.sub(r"\s+", " ", text).strip()


def should_drop_title(title: str, first_heading: str) -> bool:
    """Suppress an exact title duplicate or a delimiter-separated site wrapper."""
    t, h = _norm(title), _norm(first_heading)
    if not t or not h:
        return False
    if t == h:
        return True
    if len(h) < 8:
        return False
    delimiter = r"(?:\s+[\u2014\u2013-]\s+|\s*\|\s*)"
    return bool(re.fullmatch(re.escape(h) + delimiter + r".+", t) or re.fullmatch(r".+" + delimiter + re.escape(h), t))


def same_document(base_url: str | None, resolved) -> bool:
    """True when a resolved link points at the page being read (any fragment)."""
    if not base_url:
        return False
    base = urlsplit(base_url)

    def key(parts):
        return (
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path or "/",
            parts.query,
        )

    return key(base) == key(resolved)


_TERMINAL_SECTION_HEADINGS = frozenset(
    {
        "references",
        "external links",
        "see also",
        "further reading",
        "bibliography",
        "notes",
        "citations",
        "notes and references",
        "references and further reading",
        "external resources",
    }
)

_TERMINAL_START_PREFIXES = ("release files", "release history")
_TERMINAL_FOLLOWER_PREFIXES = (
    "security for",
    "provenance",
    "no provenance",
    "a note on package security",
    "source distribution",
    "built distribution",
)
_VERSION_HEADING_RE = re.compile(r"\d+(?:\.\w+)+(?:\s|$)")


def _is_terminal_start(heading: str) -> bool:
    return heading in _TERMINAL_SECTION_HEADINGS or heading.startswith(
        _TERMINAL_START_PREFIXES
    )


def _is_terminal_follower(heading: str) -> bool:
    return (
        _is_terminal_start(heading)
        or heading.startswith(_TERMINAL_FOLLOWER_PREFIXES)
        or _VERSION_HEADING_RE.match(heading) is not None
    )


def remove_terminal_sections(text: str) -> tuple[str, int]:
    """Remove a trailing cluster of recognized terminal non-body sections.

    A terminal region begins at the first recognized terminal heading only
    when every subsequent heading is also recognized as terminal. This avoids
    removing a legitimate mid-document References section followed by
    substantive content. Explicit section selection is handled by callers,
    which must not invoke this function when the user requested sections.
    """
    lines = text.split("\n")
    heading_re = re.compile(r"^#{1,6}\s+(.+?)\s*$")

    headings: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = heading_re.match(line.strip())
        if match is None:
            continue

        heading = re.sub(r"\s+", " ", match.group(1)).strip().lower()
        headings.append((index, heading))

    for position, (index, heading) in enumerate(headings):
        if not _is_terminal_start(heading):
            continue

        following = headings[position + 1 :]
        if any(
            not _is_terminal_follower(following_heading)
            for _, following_heading in following
        ):
            continue

        removed = 1 + len(following)
        cleaned = "\n".join(lines[:index]).rstrip()
        if not cleaned:
            return text, 0

        return cleaned, removed

    return text, 0


_BARE_NUMBER_RE = re.compile(r"\s*\d{1,3}\.\s*")
_ATX_HEADING_RE = re.compile(r"(#{1,6})\s+\S")


def drop_empty_structure(text: str) -> tuple[str, int]:
    """Remove bare list numerals and headings that introduce no content."""
    entries: list[tuple[str, bool]] = []
    in_fence = False
    removed = 0

    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            entries.append((line, False))
            continue
        if not in_fence and _BARE_NUMBER_RE.fullmatch(line):
            removed += 1
            continue
        entries.append((line, not in_fence))

    changed = True
    while changed:
        changed = False
        result: list[tuple[str, bool]] = []
        for index, (line, prose) in enumerate(entries):
            match = _ATX_HEADING_RE.match(line) if prose else None
            if match is not None:
                level = len(match.group(1))
                following = next(
                    (l for l, _ in entries[index + 1 :] if l.strip()), None
                )
                next_match = _ATX_HEADING_RE.match(following) if following else None
                empty = following is None or (
                    next_match is not None and len(next_match.group(1)) <= level
                )
                if empty:
                    removed += 1
                    changed = True
                    continue
            result.append((line, prose))
        entries = result

    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(l for l, _ in entries)).strip()
    if not cleaned:
        return text, 0
    return cleaned, removed
