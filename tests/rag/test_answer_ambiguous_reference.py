import pytest

from bintu.rag.answer import RagAnswerService


def _svc():
    return RagAnswerService.__new__(RagAnswerService)


@pytest.mark.parametrize(
    "query",
    ["When should I change it?", "Should I do that to the workspace?"],
)
def test_pronoun_with_no_named_subject_is_ambiguous(query):
    assert _svc()._is_ambiguous_reference(query)


@pytest.mark.parametrize(
    "query",
    [
        "Who started the town and where did he come from?",
        "Why is the place called what it is?",
        "What is a workspace?",
    ],
)
def test_named_subject_is_not_ambiguous(query):
    assert not _svc()._is_ambiguous_reference(query)
