import pytest

from bintu.extraction.summarizer import _is_eligible_summary_sentence


@pytest.mark.parametrize(
    "fragment",
    ["```shell", "#", "Note:", "Sept.", "http", "Python", "See also:", "Fig. 3."],
)
def test_fragments_are_not_summary_candidates(fragment):
    assert _is_eligible_summary_sentence(fragment) is False


def test_normal_sentence_is_a_summary_candidate():
    sentence = "The parser rejects malformed input before any network call is made."
    assert _is_eligible_summary_sentence(sentence) is True
