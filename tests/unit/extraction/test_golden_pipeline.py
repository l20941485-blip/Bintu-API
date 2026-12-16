"""End-to-end HTML to semantic chunks checks for code-heavy pages."""

from bintu.extraction.cleaner import (
    normalize_markdown,
    strip_noise_lines,
    suppress_boilerplate_lines,
)
from bintu.extraction.dedupe import dedupe_blocks, dedupe_lines, dedupe_paragraphs
from bintu.extraction.html_extract import extract_text_result
from bintu.extraction.rag_chunking import split_semantic_chunks

FENCE = "\x60" * 3


def _pipeline(html: str) -> str:
    extracted = extract_text_result(
        html.encode("utf-8"),
        1_000_000,
        base_url="https://example.com/",
    )
    text = strip_noise_lines(extracted.text)
    text = normalize_markdown(text)
    text, _ = dedupe_blocks(text)
    text, _ = dedupe_paragraphs(text)
    text, _ = dedupe_lines(text)
    text, _ = suppress_boilerplate_lines(text)
    return text


def _check(html: str, headings: set[str]):
    text = _pipeline(html)
    chunks = split_semantic_chunks(text, max_tokens=60)

    fence_lines = [ln for ln in text.splitlines() if ln.strip().startswith(FENCE)]
    assert len(fence_lines) % 2 == 0

    seen = {chunk.heading_path[-1] for chunk in chunks if chunk.heading_path}
    assert headings <= seen

    located = [chunk for chunk in chunks if chunk.char_start is not None]
    assert located
    for chunk in located:
        assert text[chunk.char_start : chunk.char_end] == chunk.text
    return text, chunks


def test_repeated_bare_code_blocks_keep_fences_and_sections() -> None:
    block = "<pre>x = 1\nprint(x)</pre>"
    html = (
        "<html><body><article><h1>Guide</h1>"
        f"<h2>First</h2><p>First section prose with enough words to count.</p>{block}"
        f"<h2>Second</h2><p>Second section prose with enough words to count.</p>{block}"
        f"<h2>Third</h2><p>Third section prose with enough words to count.</p>{block}"
        "<h2>Fourth</h2><p>Fourth section prose with enough words to count.</p>"
        "</article></body></html>"
    )

    text, _ = _check(html, {"First", "Second", "Third", "Fourth"})

    assert text.count("print(x)") == 3


def test_code_inside_table_cell_does_not_swallow_later_sections() -> None:
    html = (
        "<html><body><article><h1>Types</h1><h2>Table</h2>"
        "<table><tr><th>Type</th><th>Example</th></tr>"
        '<tr><td>str</td><td><pre>"""multi line"""</pre></td></tr></table>'
        "<h2>Afterwards</h2><p>Prose after the table with enough words to count.</p>"
        "</article></body></html>"
    )

    _check(html, {"Table", "Afterwards"})


def test_doctest_sessions_stay_fenced_and_sections_survive() -> None:
    session = "<pre>&gt;&gt;&gt; a = 1\n&gt;&gt;&gt; a\n1</pre>"
    html = (
        "<html><body><article><h1>Tutorial</h1>"
        f"<h2>Intro</h2><p>Intro prose with enough words to count here.</p>{session}"
        f"<h2>Later</h2><p>Later prose with enough words to count here.</p>{session}"
        "</article></body></html>"
    )

    text, _ = _check(html, {"Intro", "Later"})

    assert text.count(">>> a = 1") == 2
