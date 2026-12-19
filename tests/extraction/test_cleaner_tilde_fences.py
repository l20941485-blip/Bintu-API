from bintu.extraction.cleaner import normalize_markdown


def test_normalize_markdown_leaves_tilde_fence_content_untouched() -> None:
    text = "~~~\nfoo  \n\n\n\nbar\n~~~"

    assert normalize_markdown(text) == text
