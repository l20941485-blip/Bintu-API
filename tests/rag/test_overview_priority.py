from bintu.rag.retrieval import RetrievedChunk
from tests.rag.test_answer_conceptual import rfc_chunk, service


def _chunk(cid, text, path):
    return RetrievedChunk(
        chunk_id=cid, revision_id="r", document_id="d", text=text, score=1.0,
        source_url="u", final_url=None, heading_path=path, access_labels=(),
    )


def test_overview_prefers_abstract_over_conclusion():
    conclusion = _chunk(
        "c1",
        "We show that the model trains faster than recurrent layers on translation tasks.",
        ("Paper", "7 Conclusion"),
    )
    abstract = _chunk(
        "c2",
        "We propose a new simple network architecture, the Transformer, based solely on attention mechanisms.",
        ("Paper", "Abstract"),
    )
    svc = service(rfc_chunk())
    out = svc._overview_fallback(
        (conclusion, abstract), "What is the central claim of this research paper?"
    )
    assert out and out[0][0].chunk_id == "c2"


def test_overview_skips_question_lines():
    faq = _chunk(
        "c1", "What is the middle-income trap and why does it matter today?",
        ("Report", "Summary"),
    )
    svc = service(rfc_chunk())
    assert svc._overview_fallback((faq,), "What is the central claim of this report?") == []
