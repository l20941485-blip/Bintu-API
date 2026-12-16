"""Shared Markdown code-fence parsing."""

import re

_FENCE_RUN = re.compile(r"^(\x60{3,}|~{3,})(.*)$")


def fence_open(stripped: str) -> tuple[str, int] | None:
    """Return (fence char, length) when the stripped line opens a fence."""
    match = _FENCE_RUN.match(stripped)
    if match is None:
        return None
    marker, info = match.groups()
    if marker[0] == "\x60" and "\x60" in info:
        return None
    return marker[0], len(marker)


def is_fence_close(stripped: str, fence_char: str, fence_len: int) -> bool:
    """Return True when the stripped line closes a fence of this kind."""
    run = len(stripped) - len(stripped.lstrip(fence_char))
    return run >= fence_len and not stripped[run:].strip()


def find_fence_close(
    lines: list[str], start: int, fence_char: str, fence_len: int
) -> int | None:
    """Return the index of the closing fence at or after start, if any."""
    for index in range(start, len(lines)):
        if is_fence_close(lines[index].strip(), fence_char, fence_len):
            return index
    return None


def has_fence_close(
    lines: list[str], start: int, fence_char: str, fence_len: int
) -> bool:
    return find_fence_close(lines, start, fence_char, fence_len) is not None


def fence_blocks(lines: list[str]) -> list[tuple[int, int]]:
    """Return (opener index, closer index) for every properly closed fence.

    An opener with no closer is plain text and yields no block.
    """
    blocks: list[tuple[int, int]] = []
    index = 0
    while index < len(lines):
        opened = fence_open(lines[index].strip())
        if opened is not None:
            close = find_fence_close(lines, index + 1, *opened)
            if close is not None:
                blocks.append((index, close))
                index = close + 1
                continue
        index += 1
    return blocks


def fence_protected_flags(lines: list[str]) -> list[bool]:
    """Mark lines that belong to a properly closed fenced block.

    An opener with no closer is plain text, matching the chunker.
    """
    flags = [False] * len(lines)
    for start, end in fence_blocks(lines):
        for covered in range(start, end + 1):
            flags[covered] = True
    return flags


def open_fence_at_end(lines: list[str]) -> tuple[int, str, int] | None:
    """Return (opener index, fence char, length) of a fence that is never closed."""
    index = 0
    while index < len(lines):
        opened = fence_open(lines[index].strip())
        if opened is None:
            index += 1
            continue
        close = find_fence_close(lines, index + 1, *opened)
        if close is None:
            return (index, *opened)
        index = close + 1
    return None
