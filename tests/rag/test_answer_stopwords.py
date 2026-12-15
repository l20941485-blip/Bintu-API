from bintu.rag.answer import RagAnswerService


def _svc():
    return RagAnswerService.__new__(RagAnswerService)


def test_pronoun_and_question_words_are_not_query_terms():
    terms = _svc()._query_terms("Why is the place called what it is?")
    assert terms == frozenset({"place", "call"})


def test_origin_question_keeps_only_informative_terms():
    terms = _svc()._query_terms(
        "Who started the town and where did he come from?"
    )
    assert terms == frozenset({"start", "town", "come"})
