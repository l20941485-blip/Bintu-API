from bintu.rag.retrieval import RetrievedChunk
from tests.rag.test_answer_conceptual import rfc_chunk, service


def _chunk(text, path=("Paper", "3 Model Architecture")):
    return RetrievedChunk(
        chunk_id="c", revision_id="r", document_id="d", text=text, score=1.0,
        source_url="u", final_url=None, heading_path=path, access_labels=(),
    )


def test_how_many_prefers_statement_with_a_number():
    chunk = _chunk(
        "The model has many layers in its encoder stack. "
        "The model encoder is a stack of N = 6 identical layers."
    )
    out = service(rfc_chunk())._select_evidence(
        (chunk,), "How many encoder layers does the model use?"
    )
    assert out and "6" in out[0][1]


def test_why_question_keeps_preceding_sentence():
    chunk = _chunk(
        "In this work we propose a model architecture eschewing recurrence entirely. "
        "The Transformer allows for significantly more parallelization and faster training."
    )
    out = service(rfc_chunk())._select_evidence(
        (chunk,), "Why can the Transformer be parallelized more easily than RNNs?"
    )
    assert any("recurrence" in statement for _, statement, _ in out)


def test_question_lines_are_never_answers():
    chunk = _chunk(
        "What is the middle-income trap and why does it matter today?",
        ("Report", "Chapter Summaries"),
    )
    out = service(rfc_chunk())._select_evidence(
        (chunk,), "Why is escaping the middle-income trap harder today?"
    )
    assert out == []


def test_explain_question_keeps_several_statements():
    chunk = _chunk(
        "The 3i strategy combines investment, infusion and innovation for middle-income countries. "
        "Countries adopt the 3i strategy in stages as their incomes rise."
    )
    out = service(rfc_chunk())._select_evidence(
        (chunk,), "Explain the 3i strategy recommended for middle-income countries."
    )
    assert len(out) == 2
