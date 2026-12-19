from bintu.extraction.summarizer import (
    _active_heading,
    _line_contexts,
    _split_extractive_sentences,
    _units,
)

F = "\x60" * 3


def test_closed_block_is_one_unit_with_blank_line_inside() -> None:
    block = f"{F}python\nx = 1\n\ny = 2\n{F}"

    assert _units(f"intro\n{block}\noutro") == ["intro", block, "outro"]


def test_adjacent_and_tilde_blocks_stay_separate_units() -> None:
    first = f"{F}\na\n{F}"
    second = "~~~\nb\n~~~"

    assert _units(f"{first}\n{second}") == [first, second]


def test_unclosed_opener_is_plain_lines_without_invented_closer() -> None:
    assert _units(f"{F}python\nprint(1)\nafter") == [
        f"{F}python",
        "print(1)",
        "after",
    ]


def test_marker_with_info_string_does_not_close_a_block() -> None:
    text = f"{F}\nx\n{F}python\ny\n{F}"

    assert _units(text) == [text]


def test_closing_marker_is_inside_fence_for_line_contexts() -> None:
    lines = ["intro", F, "x", F, "outro"]

    flags, _ = _line_contexts(lines)

    assert flags == [False, True, True, True, False]


def test_active_heading_ignores_headings_in_closed_fence_only() -> None:
    closed = ["# A", F, "# Hidden", F, "text"]
    unclosed = ["# A", F, "# Visible", "text"]

    assert _active_heading(closed, len(closed)) == ("A",)
    assert _active_heading(unclosed, len(unclosed)) == ("Visible",)


def test_closing_fence_line_is_not_a_sentence_candidate() -> None:
    markdown = f"Intro sentence here.\n{F}\ncode line\n{F}\nOutro sentence here."

    sentences = [row[0] for row in _split_extractive_sentences(markdown)]

    assert sentences == ["Intro sentence here.", "Outro sentence here."]
