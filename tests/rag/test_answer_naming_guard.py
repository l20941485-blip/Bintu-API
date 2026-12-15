from bintu.rag.answer import RagAnswerService

svc = RagAnswerService.__new__(RagAnswerService)


def terms(q):
    return svc._query_terms(q)


def test_origin_question_rejects_description_fragment():
    t = terms("Where does the name of the harbor town come from?")
    assert not svc._satisfies_naming("Harbor town.", (), t, False)


def test_origin_question_accepts_etymology_sentence():
    t = terms("Where does the name of the harbor town come from?")
    s = "The town was named after a Norse harbor."
    assert svc._satisfies_naming(s, (), t, False)


def test_why_called_requires_cue():
    q = "Why is the harbor town called Otterby?"
    t = terms(q)
    assert not svc._satisfies_naming("Harbor town.", (), t, True)
    assert svc._satisfies_naming("It is called Otterby for the otters.", (), t, True)


def test_heading_cue_counts():
    t = terms("Where does the name come from?")
    assert svc._satisfies_naming("A Norse harbor.", ("Etymology",), t, False)


def test_plain_name_question_unaffected():
    t = terms("What is the name of the config header?")
    assert svc._satisfies_naming("The header is X-Api-Key.", (), t, False)
