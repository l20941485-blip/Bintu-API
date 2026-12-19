from bintu.extraction.summarizer import summary_text_from_payload


def test_missing_payload_gives_empty_text() -> None:
    assert summary_text_from_payload(None) == ""
    assert summary_text_from_payload({}) == ""


def test_empty_sentences_give_empty_text() -> None:
    assert summary_text_from_payload({"sentences": []}) == ""


def test_sentences_are_joined_in_payload_order() -> None:
    payload = {"sentences": [{"text": "First."}, {"text": "Second."}]}

    assert summary_text_from_payload(payload) == "First.\n\nSecond."
