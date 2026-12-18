from types import SimpleNamespace

from bintu.extraction.html_extract import extract_scholarly_meta
from bintu.rag.ingestion_workflow import _html_source_metadata

HTML = b"""<html><head><title>T</title>
<meta name="citation_author" content="Smith, Jane">
<meta name="citation_author" content="Wei, Li">
<meta name="citation_doi" content="10.1000/xyz123">
<meta name="citation_journal_title" content="Journal of Rivers">
<meta name="citation_publication_date" content="2021/03/04">
<meta name="viewport" content="width=device-width"></head><body>x</body></html>"""


def test_collects_only_scholarly_tags() -> None:
    meta = extract_scholarly_meta(HTML)
    assert meta["citation_author"] == ["Smith, Jane", "Wei, Li"]
    assert "viewport" not in meta


def test_document_becomes_source_metadata() -> None:
    result = _html_source_metadata(SimpleNamespace(body=HTML))
    assert result is not None
    assert result["doi"] == "10.1000/xyz123"
    assert result["year"] == 2021
    assert result["container"] == "Journal of Rivers"
    assert len(result["authors"]) == 2


def test_plain_page_has_no_source_metadata() -> None:
    page = SimpleNamespace(body=b"<html><head><title>x</title></head></html>")
    assert _html_source_metadata(page) is None


def test_missing_document_has_no_source_metadata() -> None:
    assert _html_source_metadata(None) is None
