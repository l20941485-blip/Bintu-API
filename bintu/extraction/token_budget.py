"""Token estimation and budget enforcement for Bintu extraction.

This module owns the canonical token approximation and the token-budget
truncation logic used across extraction and response building.

Important boundaries, invariants, or compatibility notes:
- Token counting is approximate (ceil(chars / 4)), never tokenizer-based.
- Truncation preserves Markdown structure (code fences, URLs, line/word
  boundaries) and must remain deterministic.
"""

from __future__ import annotations

import math
import re

from bintu.extraction.fences import fence_blocks, fence_open


def estimate_tokens(text: str) -> int:
    """Estimate tokens using Bintu's canonical approximation: ceil(chars /4)."""
    if not text or not text.strip():
        return 0
    return math.ceil(len(text) / 4)


def truncate_to_token_budget(text: str, max_tokens: int | None) -> tuple[str, bool]:
    """Return ``(text, truncated)`` where ``estimate_tokens(text) <= max_tokens``.

    ``max_tokens=None`` means no caller budget and returns the input unchanged.
    Truncation prefers a line boundary, then a word boundary, avoids leaving a
    dangling URL fragment, and closes a Markdown code fence it cuts through.
    """
    if max_tokens is None:
        return text, False

    if max_tokens <= 0:
        return "", bool(text)

    if estimate_tokens(text) <= max_tokens:
        return text, False

    lines = text.split("\n")
    blocks = fence_blocks(lines)
    longest = max((len(_closer_for(lines[start])) for start, _ in blocks), default=0)
    reserve = longest + 1 if blocks else 0
    max_chars = max(max_tokens * 4 - reserve, 0)

    window = text[:max_chars]

    cut = window.rfind("\n")
    if cut < max_chars * 0.5:
        cut = max(cut, window.rfind(" "))

    if cut > 0:
        window = window[:cut]

    window = window.rstrip()
    window = re.sub(r"\((?:https?://)?[^\s)]*$", "", window).rstrip()

    closer = _closer_for_cut(lines, blocks, window)
    if closer is not None:
        window = f"{window}\n{closer}"

    from bintu.extraction.cleaner import drop_empty_fences

    window = drop_empty_fences(window)

    assert estimate_tokens(window) <= max_tokens
    return window, True


def _closer_for(line: str) -> str:
    """Return the closing marker that matches an opener line."""
    opened = fence_open(line.strip())
    if opened is None:
        return "\x60" * 3
    return opened[0] * opened[1]


def _closer_for_cut(
    lines: list[str], blocks: list[tuple[int, int]], window: str
) -> str | None:
    """Return the closer for the closed block that the window cuts through.

    The window is always a prefix of the source text. An opener that is
    unclosed in the source is plain text and never gets a closer.
    """
    window_lines = window.split("\n")
    last = len(window_lines) - 1
    for start, end in blocks:
        if start > last:
            return None
        cut_inside = end > last or (
            end == last and window_lines[last] != lines[last].rstrip()
        )
        if not cut_inside:
            continue
        if fence_open(window_lines[start].strip()) is None:
            return None
        return _closer_for(window_lines[start])
    return None
