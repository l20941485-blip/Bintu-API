from types import SimpleNamespace

from bintu.rag.answer import RagAnswerService


def _chunk(text: str) -> SimpleNamespace:
    return SimpleNamespace(
        chunk_id="c1",
        text=text,
        heading_path=(),
        quote="",
        citation_origin="chunk_evidence",
    )


def _service() -> RagAnswerService:
    return RagAnswerService.__new__(RagAnswerService)


def test_query_made_only_of_generic_words_abstains() -> None:
    chunk = _chunk(
        "This page is licensed under one license. Say hello to the examples."
    )
    assert _service()._select_evidence((chunk,), "What does page one say?") == []


def test_specific_query_with_generic_words_still_answers() -> None:
    chunk = _chunk("Hello world from page one")
    selected = _service()._select_evidence((chunk,), "hello world from page one")
    assert selected


def test_inflected_stopwords_are_not_content_terms() -> None:
    service = _service()
    terms = service._query_terms("What does page one say?")
    assert service._content_terms(terms) == frozenset()


def test_request_verbs_and_pronouns_are_generic() -> None:
    service = _service()
    for query in (
        "tell me about page one",
        "summarize page one",
        "show me page one",
    ):
        terms = service._query_terms(query)
        assert service._content_terms(terms) == frozenset(), query
