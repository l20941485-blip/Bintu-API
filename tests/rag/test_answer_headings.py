from bintu.rag.answer import RagAnswerService


def test_candidate_statements_skip_plain_headings():
    service = RagAnswerService(retrieval_service=None)
    text = (
        "## Page 4\n\n3. Opening Hours\n"
        "The station is open Monday to Friday from 08:00 to 18:00. "
        "On Saturdays it opens from 09:00 to 13:00."
    )
    statements = service._candidate_statements(text)
    assert "Opening Hours" not in statements
    assert "On Saturdays it opens from 09:00 to 13:00." in statements


def test_candidate_statements_join_wrapped_lines():
    service = RagAnswerService(retrieval_service=None)
    text = (
        "3. Opening Hours\n"
        "The station is open Monday to Friday from 08:00 to 18:00. On Saturdays it opens from 09:00 to\n"
        "13:00. It is closed on Sundays."
    )
    statements = service._candidate_statements(text)
    assert "On Saturdays it opens from 09:00 to\n13:00." in statements
    assert all(statement in text for statement in statements)
