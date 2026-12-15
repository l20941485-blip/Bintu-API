from bintu.extraction.summarizer import _split_extractive_sentences


def _texts(doc: str) -> list[str]:
    return [candidate[0] for candidate in _split_extractive_sentences(doc)]


def test_table_separator_rows_are_not_candidates():
    doc = (
        "# T\n\n"
        "Name | Value\n--- | ---\nAlpha | One\n\n"
        "| A | B |\n| :--- | ---: |\n\n"
        "A real sentence here.\n"
    )
    texts = _texts(doc)
    assert "--- | ---" not in texts
    assert "| :--- | ---: |" not in texts
    assert "A real sentence here." in texts


def test_dashes_inside_prose_are_kept():
    doc = "# T\n\nUse --- carefully in prose.\n"
    assert "Use --- carefully in prose." in _texts(doc)
