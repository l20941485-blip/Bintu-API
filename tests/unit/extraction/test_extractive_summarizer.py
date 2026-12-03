from bintu.extraction.summarizer import build_extractive_summary


def test_leading_mode_returns_first_eligible_sentences_in_order():
    markdown = (
        "# Guide\n\n"
        "Bintu extracts clean Markdown for retrieval.\n\n"
        "It preserves headings and source context.\n\n"
        "## Usage\n\n"
        "Call the extraction endpoint with a public URL."
    )

    summary = build_extractive_summary(
        markdown,
        mode="leading",
        sentence_count=2,
    )

    assert summary.mode == "leading"
    assert summary.text == (
        "Bintu extracts clean Markdown for retrieval.\n\n"
        "It preserves headings and source context."
    )
    assert [sentence.text for sentence in summary.sentences] == [
        "Bintu extracts clean Markdown for retrieval.",
        "It preserves headings and source context.",
    ]


def test_key_sentences_preserves_source_order():
    markdown = (
        "# Guide\n\n"
        "Bintu extracts clean Markdown for retrieval.\n\n"
        "It preserves headings and source context.\n\n"
        "## Usage\n\n"
        "Call the extraction endpoint with a public URL."
    )

    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=2,
    )

    assert summary.mode == "key_sentences"
    assert len(summary.sentences) == 2
    assert summary.sentences[0].char_start < summary.sentences[1].char_start
    assert all(sentence.text in markdown for sentence in summary.sentences)


def test_headings_are_not_summary_sentences():
    markdown = (
        "# Guide\n\n"
        "Meaningful body content with enough information.\n\n"
        "## References\n\n"
        "[1] Example reference."
    )

    summary = build_extractive_summary(
        markdown,
        mode="leading",
        sentence_count=1,
    )

    assert summary.sentences[0].text == (
        "Meaningful body content with enough information."
    )


def test_short_document_reports_truncation():
    markdown = "# Guide\n\nOnly one useful sentence exists here."

    summary = build_extractive_summary(
        markdown,
        mode="leading",
        sentence_count=3,
    )

    assert summary.returned_sentence_count == 1
    assert summary.truncated is True


def test_empty_markdown_returns_empty_summary():
    summary = build_extractive_summary(
        "",
        mode="leading",
        sentence_count=3,
    )

    assert summary.text == ""
    assert summary.sentences == ()
    assert summary.truncated is False


def test_key_sentences_avoid_near_duplicate_sentences():
    markdown = (
        "# Guide\n\n"
        "Bintu extracts clean Markdown and preserves source context.\n\n"
        "Bintu extracts clean Markdown and preserves source context.\n\n"
        "The extraction service supports deterministic caching.\n\n"
        "It also returns source offsets for selected sentences."
    )

    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=2,
    )

    texts = [sentence.text for sentence in summary.sentences]

    assert len(texts) == 2
    assert len(set(texts)) == 2
    assert (
        "Bintu extracts clean Markdown and preserves source context."
        in texts
    )
    assert (
        "The extraction service supports deterministic caching."
        in texts
        or "It also returns source offsets for selected sentences."
        in texts
    )


def test_key_sentences_prefers_informative_sentences():
    markdown = (
        "# Guide\n\n"
        "This page explains Bintu.\n\n"
        "Bintu extracts clean Markdown and returns source offsets.\n\n"
        "The extraction service supports deterministic caching."
    )

    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=2,
    )

    texts = [sentence.text for sentence in summary.sentences]

    assert (
        "Bintu extracts clean Markdown and returns source offsets."
        in texts
    )
    assert (
        "The extraction service supports deterministic caching."
        in texts
    )


def test_key_sentences_supports_cjk_sentence_boundaries():
    markdown = (
        "# æŒ‡å—\n\n"
        "è¿™æ˜¯ç¬¬ä¸€ä¸ªå®Œæ•´çš„å¥å­ï¼Œè¯´æ˜Žæå–æœåŠ¡å¦‚ä½•å·¥ä½œã€‚\n"
        "è¿™æ˜¯ç¬¬äºŒä¸ªå®Œæ•´çš„å¥å­ï¼Œè§£é‡Šæ¥æºåç§»é‡ã€‚\n\n"
        "ç¬¬ä¸‰ä¸ªå¥å­ä»‹ç»ç¡®å®šæ€§ç¼“å­˜ã€‚"
    )

    summary = build_extractive_summary(
        markdown,
        mode="leading",
        sentence_count=3,
    )

    texts = [sentence.text for sentence in summary.sentences]

    assert texts == [
        "è¿™æ˜¯ç¬¬ä¸€ä¸ªå®Œæ•´çš„å¥å­ï¼Œè¯´æ˜Žæå–æœåŠ¡å¦‚ä½•å·¥ä½œã€‚",
        "è¿™æ˜¯ç¬¬äºŒä¸ªå®Œæ•´çš„å¥å­ï¼Œè§£é‡Šæ¥æºåç§»é‡ã€‚",
        "ç¬¬ä¸‰ä¸ªå¥å­ä»‹ç»ç¡®å®šæ€§ç¼“å­˜ã€‚",
    ]
    assert summary.sentences[0].char_start < summary.sentences[1].char_start
    assert summary.sentences[1].char_start < summary.sentences[2].char_start


def test_key_sentences_supports_unicode_uppercase_boundaries():
    markdown = (
        "# Guide\n\n"
        "Ceci est la premiÃ¨re phrase de lâ€™exemple.\n"
        "Ã‰galement, cette phrase doit Ãªtre sÃ©parÃ©e correctement.\n\n"
        "Cette derniÃ¨re phrase explique les dÃ©calages source."
    )

    summary = build_extractive_summary(
        markdown,
        mode="leading",
        sentence_count=3,
    )

    texts = [sentence.text for sentence in summary.sentences]

    assert texts == [
        "Ceci est la premiÃ¨re phrase de lâ€™exemple.",
        "Ã‰galement, cette phrase doit Ãªtre sÃ©parÃ©e correctement.",
        "Cette derniÃ¨re phrase explique les dÃ©calages source.",
    ]





def test_key_sentences_deduplicates_redundant_statements_in_order() -> None:
    from bintu.extraction.summarizer import build_extractive_summary

    markdown = (
        "## Overview\n\n"
        "Worker threads isolate blocking database calls from the asyncio event loop. "
        "Worker threads isolate blocking database calls from the asyncio event loop.\n\n"
        "## Timeouts\n\n"
        "Explicit two-second timeouts prevent stalled requests from exhausting connection pools. "
        "Explicit two-second timeouts prevent stalled requests from exhausting connection pools.\n\n"
        "## Observability\n\n"
        "Structured timeout metrics record upstream latency across retrieval endpoints."
    )
    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=3,
    )

    sentence_texts = [sentence.text for sentence in summary.sentences]
    assert summary.mode == "key_sentences"
    assert len(sentence_texts) <= 3
    assert len(sentence_texts) == len(set(sentence_texts))
    assert any("Worker threads isolate blocking database calls" in s for s in sentence_texts)
    assert any("Explicit two-second timeouts prevent stalled requests" in s for s in sentence_texts)

def test_extractive_summary_preserves_version_numbers_and_abbreviations() -> None:
    markdown = (
        "## Release Notes\n\n"
        "Version 1.4.0 improves extraction speed across documents. "
        "It supports e.g. HTML and Markdown inputs reliably. "
        "2026 benchmarks confirm steady throughput across retrieval runs."
    )

    summary = build_extractive_summary(
        markdown,
        mode="leading",
        sentence_count=3,
    )

    texts = [sentence.text for sentence in summary.sentences]
    assert texts[0] == "Version 1.4.0 improves extraction speed across documents."
    assert texts[1].strip() == "It supports e.g. HTML and Markdown inputs reliably."
    assert texts[2].strip() == "2026 benchmarks confirm steady throughput across retrieval runs."

def test_active_heading_ignores_fenced_and_comment_lines():
    from bintu.extraction.summarizer import _active_heading

    lines = [
        "# 8. Errors and Exceptions",
        "## 8.5. Exception Chaining",
        "```python",
        "# fenced comment",
        "```",
        "# exc must be exception instance or None.",
        "Some prose under exception chaining.",
        "# Strategy:  Create a new collection",
        "# point is an (x, y) tuple",
    ]

    expected = ("8. Errors and Exceptions", "8.5. Exception Chaining")
    for idx in range(2, len(lines)):
        assert _active_heading(lines, idx) == expected

def test_active_heading_handles_skipped_levels_and_multiple_fences():
    from bintu.extraction.summarizer import _active_heading

    lines = [
        "# Chapter 1",
        "### Deep Subsection Without H2",
        "First prose line under deep subsection.",
        "```bash",
        "# shell comment inside fence",
        "```",
        "# Create temporary directory",
        "Second prose line still under deep subsection.",
        "## Sibling H2 After Deep Subsection",
        "Third prose line under sibling H2.",
    ]

    assert _active_heading(lines, 2) == ("Chapter 1", "Deep Subsection Without H2")
    assert _active_heading(lines, 4) == ("Chapter 1", "Deep Subsection Without H2")
    assert _active_heading(lines, 7) == ("Chapter 1", "Deep Subsection Without H2")
    assert _active_heading(lines, 9) == ("Chapter 1", "Sibling H2 After Deep Subsection")


def test_key_sentences_exclude_url_bearing_heading_path():
    markdown = """# Guide

## The range() [Function](https://docs.python.org/3/builtins/stdtypes.html)

The given end point is never part of the generated sequence. It is possible to let the range start at another number.

Python provides several kinds of errors. Exceptions are raised when errors occur.
"""

    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=2,
    )

    assert all(
        "http" not in " > ".join(sentence.heading_path).lower()
        for sentence in summary.sentences
    )



def test_key_sentences_exclude_markdown_link_sentence():
    markdown = """# Guide

As described in [RFC 2606](https://example.com/rfc2606), domains are reserved.

Python provides several kinds of errors. Exceptions are raised when errors occur.
"""

    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=2,
    )

    assert all("http" not in sentence.text.lower() for sentence in summary.sentences)
    assert all("example.com" not in sentence.text for sentence in summary.sentences)



def test_build_extractive_summary_excludes_comment_headings():
    from bintu.extraction.summarizer import build_extractive_summary

    markdown = """# 4. More Control Flow Tools

## 4.2. for Statements

# Create a sample collection

# point is an (x, y) tuple

Iterating over a copy lets you safely modify the original sequence while looping through its items.

## 4.3. The range() Function

Generating arithmetic progressions of numbers is straightforward when you need index-based loops.
"""

    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=2,
    )
    sentences = getattr(summary, "sentences", [])
    paths = [
        item.get("heading_path") if isinstance(item, dict) else getattr(item, "heading_path", None)
        for item in sentences
    ]

    assert paths
    for path in paths:
        assert "Create a sample collection" not in path
        assert "point is an (x, y) tuple" not in path
        assert path[0] == "4. More Control Flow Tools"
