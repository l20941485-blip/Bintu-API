"""Retrieval-oriented semantic chunking for RAG ingestion.

This module is intentionally separate from the legacy token-budget chunker.
The legacy chunker remains the default because it is stable and widely used;
semantic chunking is opt-in while its retrieval guarantees mature.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

try:
    from bintu.common.fetch import compute_approx_tokens as count_tokens
except ImportError:
    import math

    def count_tokens(text: str) -> int:
        if not text or not text.strip():
            return 0
        return math.ceil(len(text) / 4)


CHUNKER_VERSION = "semantic-v3"
_LEGACY_CHUNKER_VERSION = "semantic-v2"

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_OPEN = re.compile(r"^(?:```|~~~)")
_URL = re.compile(r"https?://[^\s)]+")
_TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")


@dataclass(frozen=True)
class SemanticChunk:
    index: int
    text: str
    approx_tokens: int
    tokens: int
    chunk_strategy: str
    chunk_id: str
    heading_path: list[str] = field(default_factory=list)
    section_index: int = 0
    contains_code: bool = False
    contains_table: bool = False
    contains_links: bool = False
    link_count: int = 0
    char_start: int | None = None
    char_end: int | None = None
    source_url: str | None = None
    final_url: str | None = None
    content_sha256: str | None = None
    extracted_at: str | None = None


@dataclass(frozen=True)
class _Heading:
    offset: int
    level: int
    text: str
    path: tuple[str, ...]


def make_chunk_id(
    *,
    source_url: str,
    content_sha256: str,
    chunk_strategy: str,
    heading_path: tuple[str, ...] = (),
    occurrence: int = 0,
    chunk_index: int | None = None,
    max_tokens: int | None = None,
    overlap_tokens: int | None = None,
) -> str:
    """Build a chunk ID.

    Without ``chunk_index`` the ID is position-independent: unchanged chunks keep
    their ID when other sections are added or moved. Passing ``chunk_index`` selects
    the legacy revision-scoped form used by storage fallbacks, unchanged from v2.
    """
    unset_max = "unset" if max_tokens is None else str(max_tokens)
    unset_overlap = "unset" if overlap_tokens is None else str(overlap_tokens)
    if chunk_index is not None:
        material = "\n".join(
            [
                _LEGACY_CHUNKER_VERSION,
                source_url,
                content_sha256,
                chunk_strategy,
                unset_max,
                unset_overlap,
                str(chunk_index),
            ]
        )
    else:
        material = "\n".join(
            [
                CHUNKER_VERSION,
                source_url,
                content_sha256,
                chunk_strategy,
                "\x1f".join(heading_path),
                str(occurrence),
                unset_max,
                unset_overlap,
            ]
        )
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"



_SNIPPET_COMMENT_RE = re.compile(
    r"^(?:"
    r"version\s+in\s+(?:filename|query)"
    r"|hash\s+in\s+(?:filename|query)"
    r"|response\s+for\s+\S+"
    r"|if\s+you\s+(?:never|can't|cannot)\b.*"
    r")$",
    re.IGNORECASE,
)

_SNIPPET_FOLLOW_RE = re.compile(
    r"^(?:[A-Za-z0-9_.-]+\.(?:js|css|html|json|ts|tsx)(?:\?\S+)?|(?:Cache-Control|ETag|Content-Type|Last-Modified|Expires|Vary):\s*\S+)$"
)


def _is_snippet_comment_heading(
    heading_text: str,
    next_line: str | None,
    stack: list[tuple[int, str]],
) -> bool:
    """Return True when a `#` line looks like a snippet comment rather than a section heading."""
    if not stack:
        return False
    cleaned = heading_text.strip()
    if not cleaned:
        return True
    if _SNIPPET_COMMENT_RE.match(cleaned):
        return True
    if next_line is not None and _SNIPPET_FOLLOW_RE.match(next_line.strip()):
        return True
    return False

_FENCE_RUN = re.compile(r"^(\x60{3,}|~{3,})(.*)$")


def _fence_open(stripped: str) -> tuple[str, int] | None:
    match = _FENCE_RUN.match(stripped)
    if match is None:
        return None
    marker, info = match.groups()
    if marker[0] == "\x60" and "\x60" in info:
        return None
    return marker[0], len(marker)


def _is_fence_close(stripped: str, fence_char: str, fence_len: int) -> bool:
    run = len(stripped) - len(stripped.lstrip(fence_char))
    return run >= fence_len and not stripped[run:].strip()


def _has_fence_close(
    lines: list[str], start: int, fence_char: str, fence_len: int
) -> bool:
    return any(
        _is_fence_close(lines[index].strip(), fence_char, fence_len)
        for index in range(start, len(lines))
    )


def _build_headings(text: str) -> list[_Heading]:
    headings: list[_Heading] = []
    stack: list[tuple[int, str]] = []
    offset = 0
    in_fence = False
    fence_char = ""
    fence_len = 0
    raw_lines = text.splitlines(keepends=True)

    for idx, line in enumerate(raw_lines):
        line_start = offset
        line_end = offset + len(line)
        stripped = line.strip()

        opened = None if in_fence else _fence_open(stripped)
        if opened is not None and not _has_fence_close(raw_lines, idx + 1, *opened):
            opened = None
        if opened is not None:
            in_fence = True
            fence_char, fence_len = opened
        elif in_fence and _is_fence_close(stripped, fence_char, fence_len):
            in_fence = False
        elif not in_fence:
            match = _HEADING.match(line.rstrip("\r\n"))
            if match:
                level = len(match.group(1))
                heading_text = match.group(2).strip()
                next_line = raw_lines[idx + 1] if idx + 1 < len(raw_lines) else None

                if _is_snippet_comment_heading(heading_text, next_line, stack):
                    offset = line_end
                    continue

                while stack and stack[-1][0] >= level:
                    stack.pop()

                stack.append((level, heading_text))
                headings.append(
                    _Heading(
                        offset=line_start,
                        level=level,
                        text=heading_text,
                        path=tuple(heading for _, heading in stack),
                    )
                )

        offset = line_end

    return headings


Heading = _Heading


def build_headings(text: str) -> list[Heading]:
    """Build a public, fence-aware index of Markdown headings."""
    return _build_headings(text)


def _split_sections(
    text: str,
    headings: list[_Heading],
) -> list[tuple[int, int, tuple[str, ...]]]:
    if not headings:
        return [(0, len(text), ())] if text.strip() else []

    sections: list[tuple[int, int, tuple[str, ...]]] = []

    if headings[0].offset > 0:
        preamble = text[: headings[0].offset]
        if preamble.strip():
            sections.append((0, headings[0].offset, ()))

    for position, heading in enumerate(headings):
        start = heading.offset
        end = headings[position + 1].offset if position + 1 < len(headings) else len(text)
        sections.append((start, end, heading.path))

    return sections


def _is_table_block(block: str) -> bool:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    return len(lines) >= 2 and all("|" in line for line in lines)


def _has_markdown_table(text: str) -> bool:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return any(
        "|" in lines[idx] and _TABLE_SEPARATOR.match(lines[idx + 1])
        for idx in range(len(lines) - 1)
    )


def _pack_lines(lines: list[str], max_tokens: int) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []

    for line in lines:
        candidate = "\n".join([*current, line])
        if current and count_tokens(candidate) > max_tokens:
            chunks.append("\n".join(current))
            current = [line]
        else:
            current.append(line)

    if current:
        chunks.append("\n".join(current))

    return chunks


def _split_oversized_table(block: str, max_tokens: int) -> list[str]:
    lines = [line for line in block.splitlines() if line.strip()]

    if len(lines) < 3 or not _TABLE_SEPARATOR.match(lines[1]):
        return _split_by_whitespace(block, max_tokens)

    header = "\n".join(lines[:2])
    rows = lines[2:]

    if any(count_tokens(f"{header}\n{row}") > max_tokens for row in rows):
        return _split_by_whitespace(block, max_tokens)

    row_budget = max(1, max_tokens - count_tokens(header) - 1)
    packed_rows = _pack_lines(rows, row_budget)
    return [f"{header}\n{packed}" for packed in packed_rows]


_FENCE_BLOCK = re.compile(
    r"^(?P<fence>\x60{3,}(?=[^\x60\n]*\n)|~{3,})[^\n]*\n"
    r".*?^(?P=fence)[ \t]*$",
    flags=re.MULTILINE | re.DOTALL,
)


def _split_fenced_block(block: str, max_tokens: int) -> list[str]:
    if count_tokens(block) <= max_tokens:
        return [block]

    lines = block.splitlines()
    if len(lines) < 2:
        return _split_by_whitespace(block, max_tokens)

    opener = lines[0]
    fence_match = re.match(r"^\s*(`{3,}|~{3,})", opener)
    fence_token = fence_match.group(1) if fence_match else "```"
    fence_char = fence_token[0]
    fence_len = len(fence_token)

    last_stripped = lines[-1].strip()
    has_closing = (
        len(last_stripped) >= fence_len
        and all(ch == fence_char for ch in last_stripped)
    )
    closing = lines[-1] if has_closing else fence_token
    body_lines = lines[1:-1] if has_closing else lines[1:]
    body_budget = max(1, max_tokens - count_tokens(f"{opener}\n{closing}"))

    return [f"{opener}\n{piece}\n{closing}" for piece in _pack_lines(body_lines, body_budget)]


def _split_by_whitespace(text: str, max_tokens: int) -> list[str]:
    chunks: list[str] = []
    start: int | None = None
    end = 0

    for match in re.finditer(r"\S+", text):
        if start is None:
            start, end = match.start(), match.end()
            continue

        if count_tokens(text[start : match.end()]) > max_tokens:
            chunks.append(text[start:end])
            start = match.start()

        end = match.end()

    if start is not None:
        chunks.append(text[start:end])

    return chunks


def _tail_overlap(text: str, overlap_tokens: int) -> str:
    words = text.split()
    if not words:
        return ""

    tail: list[str] = []
    for word in reversed(words):
        candidate = " ".join([word, *tail])
        if count_tokens(candidate) > overlap_tokens:
            break
        tail.insert(0, word)

    return " ".join(tail)


def _touches_structural_boundary(prev_chunk: str, next_chunk: str) -> bool:
    prev_tail = prev_chunk.strip().split("\n\n")[-1] if prev_chunk.strip() else ""
    next_head = next_chunk.strip().split("\n\n")[0] if next_chunk.strip() else ""

    if _is_table_block(prev_tail) or _is_table_block(next_head):
        return True

    if _FENCE_BLOCK.search(prev_tail) and prev_tail.rstrip().endswith(("```", "~~~")):
        return True

    if _FENCE_BLOCK.match(next_head.lstrip()):
        return True

    return False


def _apply_overlap(
    chunks: list[str],
    max_tokens: int,
    overlap_tokens: int,
) -> list[str]:
    if overlap_tokens <= 0 or len(chunks) <= 1:
        return chunks

    result = [chunks[0]]

    for chunk in chunks[1:]:
        if _touches_structural_boundary(result[-1], chunk):
            result.append(chunk)
            continue

        overlap = _tail_overlap(result[-1], overlap_tokens)
        candidate = f"{overlap}\n\n{chunk}" if overlap else chunk

        while overlap and count_tokens(candidate) > max_tokens:
            words = overlap.split()
            if len(words) <= 1:
                overlap = ""
                candidate = chunk
                break

            overlap = " ".join(words[1:])
            candidate = f"{overlap}\n\n{chunk}"

        result.append(candidate)

    return result


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    from bintu.extraction.summarizer import _split_line_sentences

    spans: list[tuple[int, int]] = []
    line_start = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped:
            base = line_start + (len(line) - len(line.lstrip()))
            cursor = 0
            for sentence in _split_line_sentences(stripped):
                core = sentence.strip()
                idx = stripped.find(core, cursor)
                if idx < 0:
                    return []
                spans.append((base + idx, base + idx + len(core)))
                cursor = idx + len(core)
        line_start += len(line)
    return spans


def _split_by_sentences(text: str, max_tokens: int) -> list[str]:
    spans = _sentence_spans(text)
    if not spans:
        return _split_by_whitespace(text, max_tokens)

    pieces: list[str] = []
    start: int | None = None
    end = 0

    for sent_start, sent_end in spans:
        if count_tokens(text[sent_start:sent_end]) > max_tokens:
            if start is not None:
                pieces.append(text[start:end])
                start = None
            pieces.extend(_split_by_whitespace(text[sent_start:sent_end], max_tokens))
            continue

        if start is None:
            start, end = sent_start, sent_end
        elif count_tokens(text[start:sent_end]) > max_tokens:
            pieces.append(text[start:end])
            start, end = sent_start, sent_end
        else:
            end = sent_end

    if start is not None:
        pieces.append(text[start:end])

    return pieces


def _split_prose(prose: str, max_tokens: int) -> list[str]:
    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", prose) if paragraph.strip()]

    pieces: list[str] = []

    for paragraph in paragraphs:
        if _is_table_block(paragraph):
            if count_tokens(paragraph) <= max_tokens:
                pieces.append(paragraph)
            else:
                pieces.extend(_split_oversized_table(paragraph, max_tokens))
            continue

        if count_tokens(paragraph) <= max_tokens:
            pieces.append(paragraph)
        else:
            pieces.extend(_split_by_sentences(paragraph, max_tokens))

    return pieces


def _locate_pieces(section: str, pieces: list[str]) -> list[tuple[int, int] | None]:
    spans: list[tuple[int, int] | None] = []
    cursor = 0
    for piece in pieces:
        idx = section.find(piece, cursor) if piece else -1
        if idx < 0:
            spans.append(None)
            continue
        spans.append((idx, idx + len(piece)))
        cursor = idx + len(piece)
    return spans


def _pack_pieces(section: str, pieces: list[str], max_tokens: int) -> list[str]:
    spans = _locate_pieces(section, pieces)

    def render(indices: list[int]) -> str:
        located = [spans[i] for i in indices]
        if all(span is not None for span in located):
            first, last = located[0], located[-1]
            assert first is not None and last is not None
            return section[first[0] : last[1]]
        return "\n\n".join(pieces[i] for i in indices)

    chunks: list[str] = []
    group: list[int] = []

    for index in range(len(pieces)):
        candidate = [*group, index]
        if group and count_tokens(render(candidate)) > max_tokens:
            chunks.append(render(group))
            group = [index]
        else:
            group = candidate

    if group:
        chunks.append(render(group))

    return chunks


def _split_section(
    section: str,
    *,
    max_tokens: int,
    overlap_tokens: int,
) -> tuple[list[str], set[int]]:
    if count_tokens(section) <= max_tokens:
        return [section], set()

    pieces: list[str] = []
    cursor = 0

    for match in _FENCE_BLOCK.finditer(section):
        prose = section[cursor : match.start()]
        if prose.strip():
            pieces.extend(_split_prose(prose, max_tokens))

        pieces.extend(_split_fenced_block(match.group(0), max_tokens))
        cursor = match.end()

    remainder = section[cursor:]
    if remainder.strip():
        pieces.extend(_split_prose(remainder, max_tokens))

    packed = _pack_pieces(section, pieces, max_tokens)
    overlapped = _apply_overlap(packed, max_tokens, overlap_tokens)
    overlapped_indices = {
        idx
        for idx, (base, final) in enumerate(zip(packed, overlapped, strict=True))
        if idx > 0 and final != base
    }
    return overlapped, overlapped_indices


def split_semantic_chunks(
    text: str,
    *,
    max_tokens: int,
    overlap_tokens: int = 0,
    source_url: str | None = None,
    final_url: str | None = None,
    content_sha256: str | None = None,
    extracted_at: str | None = None,
) -> list[SemanticChunk]:
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")

    if overlap_tokens < 0:
        raise ValueError("overlap_tokens must be non-negative")

    if overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be less than max_tokens")

    if not text or not text.strip():
        return []

    headings = _build_headings(text)
    sections = _split_sections(text, headings)
    chunks: list[SemanticChunk] = []

    for section_index, (start, end, heading_path) in enumerate(sections):
        raw_section = text[start:end]
        leading_trim = len(raw_section) - len(raw_section.lstrip())
        section_base = start + leading_trim
        section = raw_section.strip()
        if not section:
            continue

        pieces, _ = _split_section(
            section,
            max_tokens=max_tokens,
            overlap_tokens=overlap_tokens,
        )
        search_cursor = 0

        for piece in pieces:
            chunk_index = len(chunks)
            links = _URL.findall(piece)

            # Compute per-chunk hash for stability and integrity
            chunk_text_hash = hashlib.sha256(piece.encode("utf-8")).hexdigest()

            char_start: int | None = None
            char_end: int | None = None
            rel_offset = section.find(piece, search_cursor)
            if rel_offset >= 0:
                char_start = section_base + rel_offset
                char_end = char_start + len(piece)
                search_cursor = rel_offset + len(piece)

            occurrence = sum(
                1 for prev in chunks
                if prev.content_sha256 == chunk_text_hash and list(prev.heading_path) == list(heading_path)
            )

            chunks.append(
                SemanticChunk(
                    index=chunk_index,
                    text=piece,
                    approx_tokens=count_tokens(piece),
                    tokens=count_tokens(piece),
                    chunk_strategy="semantic",
                    chunk_id=make_chunk_id(
                        source_url=source_url or "",
                        content_sha256=chunk_text_hash,  # Use chunk hash, not doc hash
                        chunk_strategy="semantic",
                        heading_path=tuple(heading_path),
                        occurrence=occurrence,
                        max_tokens=max_tokens,
                        overlap_tokens=overlap_tokens,
                    ),
                    heading_path=list(heading_path),
                    section_index=section_index,
                    contains_code=("```" in piece or "~~~" in piece),
                    contains_table=_has_markdown_table(piece),
                    contains_links=bool(links),
                    link_count=len(links),
                    char_start=char_start,
                    char_end=char_end,
                    source_url=source_url,
                    final_url=final_url or source_url,
                    content_sha256=chunk_text_hash,  # Use chunk hash, not doc hash
                    extracted_at=extracted_at,
                )
            )

    return chunks
