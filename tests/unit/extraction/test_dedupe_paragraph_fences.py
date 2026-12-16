from bintu.extraction.dedupe import dedupe_paragraphs

FENCE = "\x60" * 3
PROSE = "This is a sufficiently long repeated paragraph for testing deduplication."
INTRO = "Intro paragraph that is long enough to be considered for dedupe."
CALL = "result = compute_something_long(argument_one, argument_two)"


def test_repeated_single_paragraph_code_block_is_kept() -> None:
    code = f"{FENCE}\n{CALL}\n{FENCE}"
    text = f"{INTRO}\n\n{code}\n\n{code}\n"

    cleaned, removed = dedupe_paragraphs(text)

    assert removed == 0
    assert cleaned.count("compute_something_long") == 2


def test_repeated_tilde_fenced_block_is_kept() -> None:
    code = f"~~~\n{CALL}\n~~~"
    text = f"{INTRO}\n\n{code}\n\n{code}\n"

    cleaned, removed = dedupe_paragraphs(text)

    assert removed == 0
    assert cleaned.count("compute_something_long") == 2


def test_blank_line_inside_fence_does_not_expose_content() -> None:
    fenced = f"{FENCE}\nfirst\n\n{PROSE}\n\nlast\n{FENCE}"
    text = f"{PROSE}\n\n{fenced}\n"

    cleaned, removed = dedupe_paragraphs(text)

    assert removed == 0
    assert cleaned.count(PROSE) == 2


def test_unclosed_fence_opener_does_not_disable_dedupe() -> None:
    text = f"{FENCE}python\n\n{PROSE}\n\n{PROSE}\n"

    cleaned, removed = dedupe_paragraphs(text)

    assert removed == 1
    assert cleaned.count(PROSE) == 1


def test_inline_triple_backticks_do_not_disable_dedupe() -> None:
    lead = f"Write {FENCE} at the start of a line to open a fence."
    text = f"{lead}\n\n{PROSE}\n\n{PROSE}\n"

    cleaned, removed = dedupe_paragraphs(text)

    assert removed == 1
    assert cleaned.count(PROSE) == 1
