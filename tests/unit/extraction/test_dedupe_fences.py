from bintu.extraction.dedupe import dedupe_blocks, dedupe_lines

FENCE = "\x60" * 3


def test_stray_backtick_line_does_not_hide_headings_from_dedupe_blocks() -> None:
    doc = "\n".join(
        [
            "intro",
            FENCE + ' """x""" ' + FENCE + "|",
            "## Story",
            "Same body text here.",
            "## Story",
            "Same body text here.",
        ]
    )

    cleaned, removed = dedupe_blocks(doc)

    assert removed >= 1
    assert cleaned.count("## Story") == 1


def test_dedupe_lines_keeps_repeated_lines_inside_fences() -> None:
    line = "This repeated sentence is definitely longer than forty characters."
    doc = "\n".join([line, FENCE, line, FENCE, line])

    cleaned, removed = dedupe_lines(doc)

    assert cleaned.split("\n") == [line, FENCE, line, FENCE]
    assert removed == 1
