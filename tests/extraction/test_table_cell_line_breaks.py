"""<br> inside table cells must keep the text on either side separated."""

from bintu.extraction.html_extract import extract_text_result

LAYOUT_HTML = b"""
<html><body>
<table><tr><td>
  <font>July 2023<br /><br />If you collected lists of techniques, this is the first. Work hard.<br /><br />The following paragraph starts here.</font>
</td></tr></table>
</body></html>
"""

DATA_HTML = b"""
<html><body>
<table>
  <tr><th>Name</th><th>Address</th></tr>
  <tr><td>Ada</td><td>1 Main St<br>Springfield</td></tr>
</table>
</body></html>
"""


def _text(html: bytes) -> str:
    result = extract_text_result(
        html,
        max_characters=10000,
        base_url="https://example.com/",
        links="false",
    )
    return result.text


def test_layout_cell_br_separates_paragraphs():
    text = _text(LAYOUT_HTML)
    lines = [line.strip() for line in text.splitlines()]
    assert "July 2023If" not in text
    assert "hard.The" not in text
    assert "July 2023" in lines
    assert "The following paragraph starts here." in lines


def test_data_cell_br_becomes_space_and_keeps_pipes():
    text = _text(DATA_HTML)
    assert "StSpringfield" not in text
    assert "Ada | 1 Main St Springfield" in text
