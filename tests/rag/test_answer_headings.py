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


def test_candidate_statements_skip_repl_and_traceback_lines():
    service = RagAnswerService(retrieval_service=None)
    text = (
        "If a finally clause is present, it runs as the last task.\n"
        ">>> try:\n"
        "...     raise KeyboardInterrupt\n"
        "... finally:\n"
        "...     print('Goodbye')\n"
        "Traceback (most recent call last):\n"
        '  File "<stdin>", line 2, in <module>\n'
        "The clause also runs when the try block returns."
    )
    statements = service._candidate_statements(text)
    assert "If a finally clause is present, it runs as the last task." in statements
    assert "The clause also runs when the try block returns." in statements
    assert not any(">>>" in s or "raise KeyboardInterrupt" in s for s in statements)


def test_candidate_statements_skip_bare_raise_and_colon_lead_in():
    service = RagAnswerService(retrieval_service=None)
    text = (
        "raise ValueError  # shorthand for 'raise ValueError()'\n"
        "To re-raise an exception without handling it, use the raise statement:\n"
        "The bare form re-raises the active exception."
    )
    statements = service._candidate_statements(text)
    assert not any(s.startswith("raise ValueError") for s in statements)
    assert not any(s.endswith(":") for s in statements)
    assert "The bare form re-raises the active exception." in statements


def test_candidate_statements_skip_fenced_code():
    service = RagAnswerService(retrieval_service=None)
    text = (
        "Use a context manager to close files.\n"
        "```\nwith open('f') as fh:\n    data = fh.read()\n```\n"
        "The file closes automatically."
    )
    statements = service._candidate_statements(text)
    assert "Use a context manager to close files." in statements
    assert "The file closes automatically." in statements
    assert not any("with open" in s for s in statements)


def test_candidate_statements_keep_plain_prose_rules():
    service = RagAnswerService(retrieval_service=None)
    text = (
        "1. Safety Rules\n"
        "Visitors must be accompanied at all times and must sign the visitor log at reception. "
        "Drones are prohibited within 500 metres of the station."
    )
    statements = service._candidate_statements(text)
    assert "Drones are prohibited within 500 metres of the station." in statements
