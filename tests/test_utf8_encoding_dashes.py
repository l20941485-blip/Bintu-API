from bintu_api.extraction.context import FetchedHTML, _decode_source_text
from bintu_api.extraction.html_extract import extract_main_content, extract_text_result


def test_utf8_dashes_survive_legacy_charset_hints() -> None:
    article_html = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Dashes and Typography</title></head><body><article>"
        "<h1>En and Em Dashes in Technical Writing</h1>"
        "<p>Editorial style guides define clear rules for typography across web browsers, "
        "documentation portals, and assistive screen readers. Consistent character "
        "decoding prevents silent corruption when upstream HTTP headers disagree with "
        "the actual UTF-8 byte stream returned by the origin server.</p>"
        "<h2>En Dash Ranges</h2>"
        "<p>Office hours run Monday\u2013Friday and cover pages 10\u201325 in the manual, "
        "with release windows spanning Q1\u2013Q2 across supported environments.</p>"
        "<h2>Em Dash Clauses</h2>"
        "<p>A sudden parenthetical break\u2014like this clause\u2014highlights a key "
        "distinction without breaking sentence flow or losing punctuation.</p>"
        "</article></body></html>"
    ).encode("utf-8")

    for charset in (None, "utf-8", "cp1252", "latin-1"):
        main_text, extracted_main = extract_main_content(article_html, 4000, charset, "https://example.com/dashes")
        result = extract_text_result(article_html, 4000, from_encoding=charset, base_url="https://example.com/dashes")
        decoded_source = _decode_source_text(
            FetchedHTML(
                body=article_html,
                charset=charset,
                final_url="https://example.com/dashes",
                status=200,
            )
        )

        candidates = [result.text, decoded_source]
        if extracted_main and main_text:
            candidates.append(main_text)

        for text in candidates:
            assert "\u2013" in text
            assert "\u2014" in text
            assert "\u00e2\u20ac\u201c" not in text
            assert "\u00e2\u20ac\u201d" not in text
