from bintu.extraction.chunker import apply_link_policy
from bintu.extraction.fences import fence_blocks

TEXT = (
    "See [docs](https://example.com/docs) now.\n\n"
    "~~~\nsee [x](y)\n~~~\n\n"
    "And [more](/more)."
)


def test_links_false_leaves_fenced_example_alone() -> None:
    result = apply_link_policy(TEXT, "false")

    assert "See docs now." in result
    assert "And more." in result
    assert "~~~\nsee [x](y)\n~~~" in result


def test_footnotes_keep_fence_intact_with_one_links_section() -> None:
    result = apply_link_policy(TEXT, "footnotes")
    lines = result.split("\n")

    assert fence_blocks(lines) == [(2, 4)]
    assert "see [x](y)" in lines
    assert result.count("## Links") == 1
    assert "And more [2]." in result
    assert result.endswith("1. https://example.com/docs\n2. /more")


def test_inline_policy_returns_text_unchanged() -> None:
    assert apply_link_policy(TEXT, "inline") == TEXT
