"""Token-budgeted Markdown chunking utilities.

This module owns the deterministic transformation of extracted text into
retrieval-friendly chunks: sentence/whitespace splitting, table handling,
code-fence preservation, and lead-in attachment.
"""

from __future__ import annotations

import math
import re
from urllib.parse import urljoin

from bintu.extraction.fences import fence_blocks, fence_open

try:  # same estimator as the rest of the service
    from bintu.common.fetch import compute_approx_tokens as count_tokens
except ImportError:  # standalone use and tests

    def count_tokens(text: str) -> int:
        if not text or not text.strip():
            return 0
        return math.ceil(len(text) / 4)


_HEADING_LINE = re.compile(r"^#{1,6}\s+\S")
_BOUNDARY = re.compile(r"""[.!?]+["')\]]*\s+""")
_ABBREVIATIONS = {
    "mr",
    "mrs",
    "ms",
    "dr",
    "prof",
    "st",
    "vs",
    "etc",
    "no",
    "fig",
    "e.g",
    "i.e",
    "u.s",
}


# --------------------------------------------------------------------------
# link policy
# --------------------------------------------------------------------------


_MARKDOWN_LINK = re.compile(r"(?<!\!)\[([^\]\n]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def _rewrite_links(
    text: str,
    links: str,
    base_url: str | None,
    footnote_numbers: dict[str, int],
    footnote_lines: list[str],
) -> str:
    """Rewrite Markdown links in prose; the caller owns the footnote state."""

    def replace(match: re.Match[str]) -> str:
        label = match.group(1).strip()
        url = match.group(2).strip()

        if base_url and not url.startswith(("http://", "https://", "mailto:", "#")):
            url = urljoin(base_url, url)

        if links == "false":
            if label.startswith(("http://", "https://", "mailto:")):
                return ""

            return label

        if url not in footnote_numbers:
            footnote_numbers[url] = len(footnote_numbers) + 1
            footnote_lines.append(f"{footnote_numbers[url]}. {url}")

        return f"{label} [{footnote_numbers[url]}]"

    return _MARKDOWN_LINK.sub(replace, text)


def _append_footnotes(text: str, footnote_lines: list[str]) -> str:
    if not footnote_lines:
        return text
    return text.rstrip() + "\n\n## Links\n\n" + "\n".join(footnote_lines)


def _apply_link_policy(text: str, links: str, base_url: str | None) -> str:
    """Apply link policy to Markdown prose outside fenced code."""
    if links == "inline":
        return text

    footnote_numbers: dict[str, int] = {}
    footnote_lines: list[str] = []
    transformed = _rewrite_links(text, links, base_url, footnote_numbers, footnote_lines)
    if links == "footnotes":
        transformed = _append_footnotes(transformed, footnote_lines)
    return transformed


def _fence_spans(text: str) -> list[tuple[int, int]]:
    """Character spans of closed fenced blocks, from the shared fence parser."""
    lines = text.split("\n")
    starts: list[int] = []
    position = 0
    for line in lines:
        starts.append(position)
        position += len(line) + 1
    return [(starts[first], starts[last] + len(lines[last])) for first, last in fence_blocks(lines)]


def _fence_split(text: str) -> list[str]:
    """Alternate prose and fenced segments; odd indexes are fenced blocks."""
    parts: list[str] = []
    last_end = 0
    for start, end in _fence_spans(text):
        parts.append(text[last_end:start])
        parts.append(text[start:end])
        last_end = end
    parts.append(text[last_end:])
    return parts


def _starts_with_fence(chunk: str) -> bool:
    blocks = fence_blocks(chunk.split("\n"))
    return bool(blocks) and blocks[0][0] == 0


def _fence_marker(opener: str) -> str:
    opened = fence_open(opener.strip())
    if opened is None:
        return "\x60" * 3
    return opened[0] * opened[1]


def apply_link_policy(
    text: str,
    links: str,
    base_url: str | None = None,
) -> str:
    """Apply link policy outside fenced code blocks only.

    Footnotes are numbered across the whole document and emitted once at the end.
    """
    if links == "inline":
        return text

    footnote_numbers: dict[str, int] = {}
    footnote_lines: list[str] = []
    rebuilt: list[str] = []
    last_end = 0

    for start, end in _fence_spans(text):
        prose = text[last_end:start]
        rebuilt.append(_rewrite_links(prose, links, base_url, footnote_numbers, footnote_lines))
        rebuilt.append(text[start:end])
        last_end = end

    rebuilt.append(_rewrite_links(text[last_end:], links, base_url, footnote_numbers, footnote_lines))
    result = "".join(rebuilt)
    if links == "footnotes":
        result = _append_footnotes(result, footnote_lines)
    return result


# --------------------------------------------------------------------------
# sentence / whitespace splitting
# --------------------------------------------------------------------------


def sentence_pieces(line: str) -> list[str]:
    """Split one line into sentences. A boundary needs whitespace after the
    punctuation, so example.org and URLs never split; common abbreviations
    and single-letter initials are skipped."""
    pieces: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(line):
        candidate = line[start : match.end()]
        last = candidate.split()[-1].rstrip(".!?\"')]").lower()
        if last in _ABBREVIATIONS or re.fullmatch(r"[a-z]", last):
            continue
        pieces.append(candidate.strip())
        start = match.end()
    remainder = line[start:].strip()
    if remainder:
        pieces.append(remainder)
    return [piece for piece in pieces if piece]


def _split_at_whitespace(block: str, max_tokens: int) -> list[str]:
    chunks: list[str] = []
    start: int | None = None
    end = 0
    for match in re.finditer(r"\S+", block):
        if start is None:
            start, end = match.start(), match.end()
            continue
        if count_tokens(block[start : match.end()]) > max_tokens:
            chunks.append(block[start:end])
            start = match.start()
        end = match.end()
    if start is not None:
        chunks.append(block[start:end])
    return chunks


def _pack_chunk_pieces(pieces: list[str], max_tokens: int, separator: str) -> list[str]:
    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if not piece:
            continue
        candidate = current + separator + piece if current else piece
        if current and count_tokens(candidate) > max_tokens:
            chunks.append(current)
            current = piece
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def split_long_line(line: str, max_tokens: int) -> list[str]:
    """A single line over budget: whole sentences first, then whitespace."""
    pieces: list[str] = []
    for sentence in sentence_pieces(line):
        if count_tokens(sentence) <= max_tokens:
            pieces.append(sentence)
        else:
            pieces.extend(_split_at_whitespace(sentence, max_tokens))
    return _pack_chunk_pieces(pieces, max_tokens, " ")


def split_prose_block(block: str, max_tokens: int) -> list[str]:
    """Line-first splitting: newlines (and therefore headings) are preserved."""
    if count_tokens(block) <= max_tokens:
        return [block]
    pieces: list[str] = []
    for line in block.split("\n"):
        if not line.strip():
            continue
        if count_tokens(line) <= max_tokens:
            pieces.append(line)
        else:
            pieces.extend(split_long_line(line, max_tokens))
    return _pack_chunk_pieces(pieces, max_tokens, "\n")


# --------------------------------------------------------------------------
# tables and code
# --------------------------------------------------------------------------


def _is_table_block(block: str) -> bool:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    return len(lines) >= 2 and all("|" in line for line in lines)


_TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")


def _split_oversized_table(block: str, max_tokens: int) -> list[str]:
    """Split a table by rows. When the table has a header + separator row, repeat
    both at the top of every piece so each chunk is self-describing for retrieval.
    Falls back to plain row packing when there is no header or a header plus a
    single row would not fit the budget."""
    lines = [line for line in block.splitlines() if line.strip()]
    plain = _pack_chunk_pieces(lines, max_tokens, "\n")
    if len(lines) < 3 or "|" not in lines[0] or not _TABLE_SEPARATOR.match(lines[1]):
        return plain

    header = "\n".join(lines[:2])
    rows = lines[2:]
    if any(count_tokens(f"{header}\n{row}") > max_tokens for row in rows):
        return plain
    row_budget = max_tokens - count_tokens(header) - 1
    return [f"{header}\n{packed}" for packed in _pack_chunk_pieces(rows, row_budget, "\n")]


def split_code_body(body: str, max_tokens: int) -> list[str]:
    """Oversized code: split by lines (never by sentences), long lines at whitespace."""
    if count_tokens(body) <= max_tokens:
        return [body]
    pieces: list[str] = []
    for line in body.split("\n"):
        if count_tokens(line) <= max_tokens:
            pieces.append(line)
        else:
            pieces.extend(_split_at_whitespace(line, max_tokens))
    return _pack_chunk_pieces(pieces, max_tokens, "\n")


def _split_fence(segment: str, max_tokens: int) -> list[str]:
    fence = segment.strip()
    if count_tokens(fence) <= max_tokens:
        return [fence]
    fence_lines = fence.split("\n")
    opener = fence_lines[0]
    closer = _fence_marker(opener)
    body = "\n".join(fence_lines[1:-1])
    body_budget = max(1, max_tokens - count_tokens(f"{opener}\n{closer}\n"))
    return [f"{opener}\n{part}\n{closer}" for part in split_code_body(body, body_budget)]


def _split_oversized_table_like_block(block: str, max_tokens: int) -> list[str] | None:
    """Split extracted tables whose header/separator omit Markdown pipes.

    The extractor can emit:

        Country
        ---
        cell | cell | cell

    Treat the first line as the header, the second as its separator, and
    split oversized pipe-joined rows by cells while repeating the header.
    """
    lines = [line for line in block.splitlines() if line.strip()]
    if len(lines) < 3 or not _TABLE_SEPARATOR.match(lines[1]):
        return None

    header = f"{lines[0]}\n{lines[1]}"
    header_tokens = count_tokens(header) + 1
    if header_tokens >= max_tokens:
        return None

    pieces: list[str] = []
    current: list[str] = []

    for row in lines[2:]:
        cells = [row]
        if count_tokens(f"{header}\n{row}") > max_tokens and " | " in row:
            cells = row.split(" | ")

        if any(count_tokens(cell) + header_tokens > max_tokens for cell in cells):
            return None

        for cell in cells:
            candidate = current + [cell]
            candidate_text = header + "\n" + " | ".join(candidate)
            if current and count_tokens(candidate_text) > max_tokens:
                pieces.append(header + "\n" + " | ".join(current))
                current = [cell]
            else:
                current = candidate

    if current:
        pieces.append(header + "\n" + " | ".join(current))

    return pieces


def split_block(block: str, max_tokens: int) -> list[str]:
    """Separate table runs from prose, then split each with its own rules."""
    if count_tokens(block) <= max_tokens:
        return [block]

    if _is_table_block(block):
        return _split_oversized_table(block, max_tokens)

    # Handle the extractor's pipe-less header/separator shape:
    #   Country
    #   ---
    #   cell | cell | cell
    # Normal Markdown pipe tables remain on the existing row-splitting path.
    table_like = _split_oversized_table_like_block(block, max_tokens)
    if table_like is not None:
        return table_like

    sections: list[tuple[bool, str]] = []
    current_lines: list[str] = []
    current_has_pipe: bool | None = None
    for line in block.splitlines():
        has_pipe = "|" in line
        if current_lines and has_pipe != current_has_pipe:
            sections.append((bool(current_has_pipe), "\n".join(current_lines)))
            current_lines = []
        current_lines.append(line)
        current_has_pipe = has_pipe
    if current_lines:
        sections.append((bool(current_has_pipe), "\n".join(current_lines)))

    pieces: list[str] = []
    for has_pipe, section in sections:
        if has_pipe and _is_table_block(section):
            pieces.extend(_split_oversized_table(section, max_tokens))
        else:
            pieces.extend(split_prose_block(section, max_tokens))
    return _pack_chunk_pieces(pieces, max_tokens, "\n")


# --------------------------------------------------------------------------
# chunking
# --------------------------------------------------------------------------


def _keep_lead_ins(chunks: list[str], max_tokens: int) -> list[str]:
    """Keep lead-in lines attached to what they introduce.

    * a heading that ends a chunk moves to the start of the next chunk;
    * a line ending in ":" moves to the next chunk when that chunk starts with a
      code fence ("For example:" stays with its example);
    * a chunk that begins with a table retains the active section heading from
      the preceding chunk, so a continuation table is understandable on its own.
    A move is skipped when the next chunk would exceed the budget.
    """
    chunks = list(chunks)

    for _ in range(4):  # headings and colon lines can chain
        changed = False
        for index in range(len(chunks) - 1):
            lines = chunks[index].split("\n")
            if len(lines) < 2:
                continue
            last = lines[-1]
            introduces_fence = last.rstrip().endswith(":") and _starts_with_fence(chunks[index + 1])
            if _HEADING_LINE.match(last) or introduces_fence:
                moved = f"{last}\n{chunks[index + 1]}"
                if count_tokens(moved) <= max_tokens:
                    chunks[index] = "\n".join(lines[:-1])
                    chunks[index + 1] = moved
                    changed = True
        if not changed:
            break

    # A table can begin a new chunk even when its heading was followed by prose.
    # Retain the most recent heading so the continuation remains self-describing.
    for index in range(1, len(chunks)):
        chunk = chunks[index]
        first_line = chunk.split("\n", 1)[0]
        if not _is_table_block(first_line) and not first_line.lstrip().startswith("|"):
            continue

        previous_lines = chunks[index - 1].split("\n")
        active_heading = next(
            (
                line
                for line in reversed(previous_lines)
                if _HEADING_LINE.match(line)
            ),
            "",
        )
        if not active_heading or active_heading in chunk:
            continue

        moved = f"{active_heading}\n{chunk}"
        if count_tokens(moved) <= max_tokens:
            chunks[index] = moved

    return chunks


_keep_headings_with_body = _keep_lead_ins  # backwards-compatible name


def split_into_chunks(text: str, max_tokens: int, *, keep_lead_ins: bool = True) -> list[str]:
    """Token-budgeted chunks. Fences are atomic when they fit, split with balanced
    fences when they do not. Chunks are joined line-by-line with single newlines.
    Tables that must be split repeat their header row in every piece."""
    if not text:
        return []
    if max_tokens <= 0:
        return [text]

    pieces: list[str] = []
    for index, segment in enumerate(_fence_split(text)):
        if index % 2 == 1:
            pieces.extend(_split_fence(segment, max_tokens))
            continue
        segment = segment.strip("\n")
        if segment.strip():
            pieces.extend(split_block(segment, max_tokens))

    chunks = _pack_chunk_pieces(pieces, max_tokens, "\n")
    return _keep_lead_ins(chunks, max_tokens) if keep_lead_ins else chunks
