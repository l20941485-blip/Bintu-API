from types import SimpleNamespace

from tests.rag.test_answer_conceptual import rfc_chunk, service

TEXT = (
    "Existing sequence models are slow to train on long inputs. "
    "We propose the Transformer, a new architecture based solely on attention."
)


def _chunk(heading):
    return SimpleNamespace(text=TEXT, heading_path=("Doc", heading))


def test_overview_query_returns_claim_sentence_from_abstract():
    svc = service(rfc_chunk())
    ev = svc._overview_fallback(
        (_chunk("Abstract"),), "What is the central claim of this research paper?"
    )
    assert ev and "propose the Transformer" in ev[0][1]


def test_no_fallback_for_factual_query():
    svc = service(rfc_chunk())
    assert not svc._overview_fallback((_chunk("Abstract"),), "How many layers are used?")


def test_no_fallback_outside_overview_sections():
    svc = service(rfc_chunk())
    assert not svc._overview_fallback(
        (_chunk("2 Background"),), "What is the main contribution of this paper?"
    )


def test_named_topic_absent_from_chunk_still_abstains():
    svc = service(rfc_chunk())
    assert not svc._overview_fallback(
        (_chunk("Abstract"),),
        "What is the key innovation introduced in the Kubernetes paper?",
    )


def test_named_topic_present_in_chunk_is_allowed():
    svc = service(rfc_chunk())
    ev = svc._overview_fallback(
        (_chunk("Abstract"),), "What is the main contribution of the Transformer paper?"
    )
    assert ev and "propose the Transformer" in ev[0][1]
