from bintu.extraction.summarizer import _split_extractive_sentences

DOC = (
    "# Title\n\n"
    "Intro sentence one is here. Intro sentence two follows it.\n\n"
    "## Section A\n\n"
    "```\nprint('inside fence. not a sentence.')\n```\n\n"
    "Repeated sentence appears twice.\n\n"
    "## Section B\n\n"
    "Repeated sentence appears twice.\n"
)


def test_offsets_point_at_actual_text():
    for text, start, end, _ in _split_extractive_sentences(DOC):
        assert DOC[start:end] == text


def test_fenced_code_is_skipped():
    texts = [c[0] for c in _split_extractive_sentences(DOC)]
    assert not any("inside fence" in t for t in texts)


def test_repeated_sentence_keeps_each_real_position():
    hits = [c for c in _split_extractive_sentences(DOC) if c[0] == "Repeated sentence appears twice."]
    assert len(hits) == 2
    assert hits[0][1] != hits[1][1]
    assert hits[0][3] == ("Title", "Section A")
    assert hits[1][3] == ("Title", "Section B")


def test_consecutive_identical_lines_keep_distinct_offsets():
    doc = "# T\n\nSame line here.\nSame line here.\n"
    hits = [c for c in _split_extractive_sentences(doc) if c[0] == "Same line here."]
    assert len(hits) == 2
    assert hits[0][1] != hits[1][1]
    assert doc[hits[1][1] : hits[1][2]] == "Same line here."
