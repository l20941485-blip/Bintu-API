from bintu.rag.answer import RagAnswerService


def _service() -> RagAnswerService:
    return RagAnswerService.__new__(RagAnswerService)


def test_singular_and_plural_normalize_identically() -> None:
    s = _service()
    for singular, plural in [("drone", "drones"), ("metre", "metres"), ("file", "files"), ("box", "boxes"), ("branch", "branches")]:
        assert s._normalize_term(singular) == s._normalize_term(plural)


def test_singular_question_matches_plural_statement() -> None:
    s = _service()
    query = s._query_terms("What is the drone restriction?")
    statement = "Drones are prohibited within 500 metres of the station."
    assert s._has_distinctive_match(statement, (), s._content_terms(query))
