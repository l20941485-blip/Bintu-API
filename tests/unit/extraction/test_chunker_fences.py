from bintu.extraction.chunker import (
    _fence_split,
    _starts_with_fence,
    split_into_chunks,
)

F = "\x60" * 3


def test_fence_split_alternates_prose_and_fence() -> None:
    text = "a\n~~~\nx\n~~~\nb"

    parts = _fence_split(text)

    assert parts == ["a\n", "~~~\nx\n~~~", "\nb"]
    assert "".join(parts) == text
    assert _fence_split("plain text") == ["plain text"]


def test_tilde_fence_stays_atomic_when_it_fits() -> None:
    text = "Intro:\n\n~~~\nx = 1\n~~~\n\nAfter."

    chunks = split_into_chunks(text, 1000)

    assert len(chunks) == 1
    assert "~~~\nx = 1\n~~~" in chunks[0]


def test_oversized_tilde_fence_splits_with_tilde_markers() -> None:
    body = "\n".join(f"line_{i} = {i}" for i in range(60))
    text = f"~~~python\n{body}\n~~~"

    chunks = split_into_chunks(text, 40)

    assert len(chunks) > 1
    for chunk in chunks:
        lines = chunk.split("\n")
        assert lines[0] == "~~~python"
        assert lines[-1] == "~~~"
        assert F not in chunk


def test_four_backtick_fence_containing_triple_backticks_is_atomic() -> None:
    outer = "\x60" * 4
    text = f"{outer}md\n{F}python\nx = 1\n{F}\n{outer}"

    assert split_into_chunks(text, 1000) == [text]


def test_starts_with_fence_requires_a_closed_block_at_the_start() -> None:
    assert _starts_with_fence("~~~\nx\n~~~") is True
    assert _starts_with_fence(f"{F}python\nno closer") is False
    assert _starts_with_fence(f"text\n{F}\nx\n{F}") is False
