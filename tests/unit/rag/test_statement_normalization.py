from bintu.rag.answer import RagAnswerService


def test_normalize_statement_collapses_whitespace_and_casefolds() -> None:
    first = RagAnswerService._normalize_statement("  The  Try\tStatement\nWorks.\u00a0 ")
    second = RagAnswerService._normalize_statement("the try statement works.")

    assert first == "the try statement works."
    assert first == second


def test_is_procedural_lead_in_detects_patterns_across_whitespace() -> None:
    assert RagAnswerService._is_procedural_lead_in("The   try statement works as follows.")
    assert RagAnswerService._is_procedural_lead_in("For   example:")
    assert RagAnswerService._is_procedural_lead_in("Look at the following example:")
    assert not RagAnswerService._is_procedural_lead_in(
        "Use an API key to authenticate requests."
    )


def test_is_low_information_combines_length_and_lead_in_checks() -> None:
    assert RagAnswerService._is_low_information("Short.")
    assert RagAnswerService._is_low_information("As follows.")
    assert not RagAnswerService._is_low_information(
        "Retry transient 429 and 503 responses with exponential backoff."
    )
