from bintu.extraction.fences import fence_blocks, fence_protected_flags

F = "\x60" * 3


def test_returns_closed_blocks_only() -> None:
    lines = ["a", F, "x", F, "b", "~~~", "y", "~~~", F + "python", "unclosed"]

    assert fence_blocks(lines) == [(1, 3), (5, 7)]


def test_adjacent_blocks_stay_separate() -> None:
    lines = [F, "a", F, F, "b", F]

    assert fence_blocks(lines) == [(0, 2), (3, 5)]


def test_longer_fence_contains_shorter_marker() -> None:
    lines = [F + "\x60", F, "x", F + "\x60"]

    assert fence_blocks(lines) == [(0, 3)]


def test_protected_flags_match_blocks() -> None:
    lines = ["a", F, "x", F, "b", F + "python", "tail"]

    assert fence_protected_flags(lines) == [
        False, True, True, True, False, False, False,
    ]
