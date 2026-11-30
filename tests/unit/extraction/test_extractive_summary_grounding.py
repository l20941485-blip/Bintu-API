from bintu_api.extraction.summarizer import (
    EXTRACTIVE_SUMMARY_ALGORITHM_VERSION,
    build_extractive_summary,
)

MARKDOWN = (
    "# Guide\n\n"
    "Bintu extracts clean Markdown for retrieval.\n\n"
    "It preserves headings and source context."
)


def test_selected_sentences_are_exact_source_slices():
    summary = build_extractive_summary(
        MARKDOWN,
        mode="key_sentences",
        sentence_count=2,
    )

    assert summary.sentences

    for sentence in summary.sentences:
        assert MARKDOWN[sentence.char_start:sentence.char_end] == sentence.text


def test_summary_records_internal_provenance():
    summary = build_extractive_summary(
        MARKDOWN,
        mode="key_sentences",
        sentence_count=2,
    )

    assert summary.algorithm_version == EXTRACTIVE_SUMMARY_ALGORITHM_VERSION
    assert summary.source_fingerprint


def test_summary_is_deterministic():
    first = build_extractive_summary(
        MARKDOWN,
        mode="key_sentences",
        sentence_count=2,
    )
    second = build_extractive_summary(
        MARKDOWN,
        mode="key_sentences",
        sentence_count=2,
    )

    assert first == second


def test_leading_mode_preserves_exact_source_spans():
    summary = build_extractive_summary(
        MARKDOWN,
        mode="leading",
        sentence_count=2,
    )

    for sentence in summary.sentences:
        assert MARKDOWN[sentence.char_start:sentence.char_end] == sentence.text


REDUNDANT_MARKDOWN = (
    "# Retrieval Architecture\n\n"
    "In this guide, we examine key behavior.\n\n"
    "Indexing chunks improves semantic retrieval accuracy across documents.\n\n"
    "Indexing chunks improves semantic retrieval accuracy across documents.\n\n"
    "Preserving heading paths keeps section context grounded during synthesis."
)


def test_key_sentences_suppresses_duplicates_and_preserves_source_order():
    summary = build_extractive_summary(
        REDUNDANT_MARKDOWN,
        mode="key_sentences",
        sentence_count=2,
    )

    texts = [sentence.text for sentence in summary.sentences]
    assert len(texts) == 2
    assert len(set(texts)) == 2
    assert summary.sentences[0].char_start < summary.sentences[1].char_start

    for sentence in summary.sentences:
        assert (
            REDUNDANT_MARKDOWN[sentence.char_start:sentence.char_end]
            == sentence.text
        )


ABBREVIATION_AND_VERSION_MARKDOWN = (
    "# Release Notes\n\n"
    "Version 1.4.0 improves chunking accuracy across technical docs, "
    "e.g. multi-section markdown pages.\n\n"
    "Extractive summaries remain grounded in exact source spans."
)


def test_key_sentences_avoids_splitting_versions_and_abbreviations():
    summary = build_extractive_summary(
        ABBREVIATION_AND_VERSION_MARKDOWN,
        mode="key_sentences",
        sentence_count=2,
    )

    assert summary.sentences
    for sentence in summary.sentences:
        assert (
            ABBREVIATION_AND_VERSION_MARKDOWN[sentence.char_start:sentence.char_end]
            == sentence.text
        )
        assert not sentence.text.endswith("e.g.")


REPL_AND_WHITESPACE_MARKDOWN = (
    "# 8. Errors and Exceptions\n\n"
    "First sentence in section.  Second sentence starts after spaces.\n\n"
    ">>> while True print('Hello world')\n"
    "while True print('Hello world')\n\n"
    "The parser repeats the offending line and points at the error."
)


def test_trimmed_spans_and_repl_prompt_filtering():
    summary = build_extractive_summary(
        REPL_AND_WHITESPACE_MARKDOWN,
        mode="leading",
        sentence_count=5,
    )

    assert summary.sentences
    for sentence in summary.sentences:
        assert REPL_AND_WHITESPACE_MARKDOWN[sentence.char_start:sentence.char_end] == sentence.text
        assert sentence.text == sentence.text.strip()
        assert not sentence.text.startswith((">>>", "... "))
