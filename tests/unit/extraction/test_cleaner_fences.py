from bintu.extraction.cleaner import suppress_boilerplate_lines

FENCE = "\x60" * 3


def test_repeated_fence_and_code_lines_survive() -> None:
    block = f"{FENCE}\nreturn x\n{FENCE}"
    text = "\n\n".join(
        [
            "Intro paragraph that is long enough to stay put in the document.",
            block,
            "Middle prose.",
            block,
            "More prose here.",
            block,
            "Tail",
        ]
    )

    cleaned, removed = suppress_boilerplate_lines(text)

    assert cleaned == text
    assert removed == 0


def test_repeated_label_outside_fences_is_still_removed() -> None:
    text = "\n".join(["Share", "Body one.", "Share", "Body two.", "Share", "Body three."])

    cleaned, removed = suppress_boilerplate_lines(text)

    assert removed == 3
    assert "Share" not in cleaned
