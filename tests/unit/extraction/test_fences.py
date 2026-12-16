from bintu.extraction.fences import (
    fence_open,
    fence_protected_flags,
    is_fence_close,
)

FENCE = "\x60" * 3


def test_fence_open_accepts_tagged_tilde_and_long_fences() -> None:
    assert fence_open(FENCE + "python") == ("\x60", 3)
    assert fence_open("~~~") == ("~", 3)
    assert fence_open("\x60" * 4) == ("\x60", 4)


def test_fence_open_rejects_inline_code_and_plain_text() -> None:
    assert fence_open(FENCE + ' """multi""" ' + FENCE + "|") is None
    assert fence_open("plain text") is None


def test_close_must_be_bare_and_long_enough() -> None:
    assert is_fence_close(FENCE, "\x60", 3)
    assert is_fence_close("\x60" * 5, "\x60", 3)
    assert not is_fence_close(FENCE + "lang", "\x60", 3)
    assert not is_fence_close(FENCE, "\x60", 4)


def test_protected_flags_cover_closed_blocks_only() -> None:
    lines = ["a", FENCE, "code", FENCE, "b", FENCE + "py", "unclosed", "tail"]

    assert fence_protected_flags(lines) == [
        False, True, True, True, False, False, False, False,
    ]
