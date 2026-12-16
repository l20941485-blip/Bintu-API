from bintu.extraction.fences import fence_blocks
from bintu.extraction.html_extract import extract_text_result

TICK = "\x60" * 3


def test_pre_containing_a_fence_line_gets_a_longer_fence() -> None:
    html = f"<html><body><pre>line1\n{TICK}\nline3</pre></body></html>".encode()

    text = extract_text_result(html, 10_000).text
    lines = text.split("\n")
    blocks = fence_blocks(lines)

    assert len(blocks) == 1
    start, end = blocks[0]
    assert lines[start + 1 : end] == ["line1", TICK, "line3"]
    assert len(lines[start]) > 3
