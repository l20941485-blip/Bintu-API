from bintu.rag.answer import RagAnswerService


def _svc():
    return RagAnswerService.__new__(RagAnswerService)


def test_attribution_phrase_is_not_a_required_term():
    terms = _svc()._query_terms(
        "What is the middle-income trap according to the World Bank?"
    )
    assert "world" not in terms and "bank" not in terms
    assert "trap" in terms


def test_attribution_does_not_swallow_following_words():
    terms = _svc()._query_terms("According to NIST, how is risk measured?")
    assert "risk" in terms and "measur" in terms


def test_parallelized_and_parallelization_share_a_stem():
    svc = _svc()
    assert svc._normalize_term("parallelized") == svc._normalize_term("parallelization")


def test_mandatory_matches_voluntary_and_decade_normalizes():
    svc = _svc()
    assert svc._normalize_term("mandatory") == svc._normalize_term("voluntary")
    assert svc._normalize_term("1990s") == svc._normalize_term("1990")


def test_why_question_drops_comparison_baseline():
    terms = _svc()._query_terms(
        "Why can the Transformer be parallelized more easily than RNNs?"
    )
    assert "than" not in terms and "recurrent" not in terms
    assert "paralleliz" in terms and "transformer" in terms


def test_numeric_more_than_question_keeps_than():
    terms = _svc()._query_terms("Which countries have more than 5 million people?")
    assert "than" in terms
