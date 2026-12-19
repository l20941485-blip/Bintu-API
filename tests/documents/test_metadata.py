from datetime import datetime

from bintu.documents.metadata import find_doi, find_year, from_html_meta, from_pdf, split_authors


def test_find_doi_strips_trailing_punctuation():
    text = "See https://doi.org/10.1038/s41586-020-2649-2."
    assert find_doi(text) == "10.1038/s41586-020-2649-2"


def test_find_doi_returns_none_without_doi():
    assert find_doi("no identifier here") is None
    assert find_doi(None) is None


def test_split_authors_on_separators():
    raw = "Ada Lovelace; Alan Turing and Grace Hopper & Edsger Dijkstra"
    assert split_authors(raw) == [
        "Ada Lovelace",
        "Alan Turing",
        "Grace Hopper",
        "Edsger Dijkstra",
    ]


def test_split_authors_keeps_surname_first_names_whole():
    assert split_authors(["Smith, John", "Doe, Jane"]) == ["Smith, John", "Doe, Jane"]


def test_find_year_variants():
    assert find_year("2023/05/14") == 2023
    assert find_year(datetime(2021, 3, 1)) == 2021
    assert find_year("version 99") is None
    assert find_year("3021") is None


def test_from_html_meta_reads_scholarly_tags():
    meta = {
        "citation_author": ["Smith, John", "Doe, Jane"],
        "citation_publication_date": ["2023/05/14"],
        "citation_doi": ["https://doi.org/10.1000/XYZ.1"],
        "citation_journal_title": ["Journal of Tests"],
    }
    assert from_html_meta(meta) == {
        "authors": ["Smith, John", "Doe, Jane"],
        "year": 2023,
        "doi": "10.1000/xyz.1",
        "container": "Journal of Tests",
    }


def test_from_pdf_omits_empty_fields():
    assert from_pdf(None, "no doi here") == {}
    assert from_pdf("Ada Lovelace", "doi:10.1000/abc.") == {
        "authors": ["Ada Lovelace"],
        "doi": "10.1000/abc",
    }
