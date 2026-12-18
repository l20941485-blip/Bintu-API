from bintu.documents.metadata import from_html_meta


def test_html_meta_includes_article_title():
    meta = from_html_meta({"citation_title": ["Real Title"], "citation_author": ["A B"]})
    assert meta["title"] == "Real Title"


def test_no_title_without_tag():
    assert "title" not in from_html_meta({"citation_author": ["A B"]})
