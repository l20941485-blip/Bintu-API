from types import SimpleNamespace

from tests.rag.test_answer_conceptual import rfc_chunk, service

SENTENCE = "We propose the Transformer, a new architecture based solely on attention."


def _score(query, heading):
    svc = service(rfc_chunk())
    chunk = SimpleNamespace(heading_path=("Attention Is All You Need", heading))
    return svc._weighted_score((0, 0, 0, chunk, SENTENCE), svc._query_terms(query), {})


def test_overview_question_prefers_abstract_over_background():
    q = "What is the key innovation of the Transformer architecture?"
    assert _score(q, "Abstract") > _score(q, "2 Background")


def test_factual_question_has_no_section_prior():
    q = "How does the Transformer architecture use attention?"
    assert _score(q, "Abstract") == _score(q, "2 Background")
