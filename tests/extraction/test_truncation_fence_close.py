from bintu.extraction.fences import fence_blocks
from bintu.extraction.html_extract import _truncate_extracted_text

TICK = "\x60" * 3


def test_truncation_closes_tilde_fence_with_matching_marker() -> None:
    text = "~~~~\n" + "code line\n" * 20 + "~~~~\n"

    result = _truncate_extracted_text(text, max_characters=40)
    lines = result.text.split("\n")

    assert fence_blocks(lines)
    assert lines[-1] == "~~~~"
    assert len(result.text) <= 40


def test_truncation_leaves_source_unclosed_fence_alone() -> None:
    text = TICK + "\n" + "code line\n" * 20

    result = _truncate_extracted_text(text, max_characters=40)

    assert TICK not in result.text.split("\n")[1:]
