from bintu.rag.answer import RagAnswerService


def _svc():
    return RagAnswerService.__new__(RagAnswerService)


def test_possessive_leaves_no_empty_query_term():
    terms = _svc()._query_terms("Who was the founder's family?")
    assert "" not in terms
    assert terms == frozenset({"founder", "family"})


def test_no_clause_contains_an_empty_term():
    clauses = _svc()._query_clauses("Who was the founder's family?")
    assert all("" not in clause for clause in clauses)
