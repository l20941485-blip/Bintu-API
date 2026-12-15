from bintu.extraction.cleaner import drop_empty_structure


def test_drops_bare_numerals_but_keeps_numbered_content():
    text = "# Top\n1. Real item\n2.\n3.\n4. Another item"
    cleaned, removed = drop_empty_structure(text)
    assert removed == 2
    assert "1. Real item" in cleaned and "4. Another item" in cleaned
    assert "\n2.\n" not in cleaned


def test_drops_empty_sibling_headings_but_keeps_parents_with_children():
    text = "## Sponsors\n### Gold\n### Silver\nSome text\n## Opinions\nQuote"
    cleaned, _ = drop_empty_structure(text)
    assert "## Sponsors" in cleaned
    assert "### Gold" not in cleaned
    assert "### Silver" in cleaned and "Some text" in cleaned


def test_drops_trailing_heading_and_ignores_code_fences():
    text = "# Title\nBody\n```\n2.\n# not a heading\n```\n## Empty"
    cleaned, removed = drop_empty_structure(text)
    assert removed == 1
    assert "## Empty" not in cleaned
    assert "2.\n# not a heading" in cleaned


def test_single_heading_document_is_unchanged():
    assert drop_empty_structure("# Only") == ("# Only", 0)
