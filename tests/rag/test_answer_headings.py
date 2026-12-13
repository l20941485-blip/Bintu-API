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
    assert "To re-raise an exception without handling it, use the raise statement:" in statements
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


def test_rare_query_term_outranks_generic_term_match():
    from types import SimpleNamespace

    service = RagAnswerService(retrieval_service=None)
    chunk = SimpleNamespace(heading_path=())
    else_sentence = (
        "It is useful for code that must be executed if the try clause "
        "does not raise an exception."
    )
    finally_sentence = (
        "If a finally clause is present, the finally clause will execute "
        "as the last task before the try statement completes."
    )
    filler = "A clause groups a header and a suite."
    candidates = [
        (-2, 0, 0, chunk, else_sentence),
        (-2, 0, 1, chunk, finally_sentence),
        (-1, 0, 2, chunk, filler),
    ]
    terms = service._query_terms("What does the finally clause do?")
    weights = service._term_weights(terms, candidates)
    assert service._weighted_score(
        candidates[1], terms, weights
    ) > service._weighted_score(candidates[0], terms, weights)


def test_leading_pronoun_statement_is_penalized():
    from types import SimpleNamespace

    service = RagAnswerService(retrieval_service=None)
    chunk = SimpleNamespace(heading_path=())
    pronoun = "It closes the drone bay on Sundays."
    explicit = "The station closes the drone bay on Sundays."
    candidates = [(-3, 0, 0, chunk, pronoun), (-3, 0, 1, chunk, explicit)]
    terms = service._query_terms("When does the station close the drone bay?")
    weights = service._term_weights(terms, candidates)
    assert service._weighted_score(
        candidates[1], terms, weights
    ) > service._weighted_score(candidates[0], terms, weights)
