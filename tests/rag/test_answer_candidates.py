from tests.rag.test_answer_conceptual import rfc_chunk, service


def _statements(text):
    return service(rfc_chunk())._candidate_statements(text)


def test_abbreviation_does_not_split_sentence():
    text = (
        "Congress directed this in the National AI Initiative Act of 2020 "
        "(P.L. 116-283), the goal of the framework is to manage risk. Next sentence here."
    )
    out = _statements(text)
    assert len(out) == 2
    assert out[0].startswith("Congress directed") and "116-283), the goal" in out[0]


def test_digit_or_capital_after_period_still_splits():
    out = _statements("The share rose in 2020. 34 economies reached high income. They grew fast.")
    assert len(out) == 3


def test_et_al_lowercase_follow_not_split():
    out = _statements("Vaswani et al. showed that attention alone suffices for translation.")
    assert len(out) == 1


def test_captions_and_latex_are_not_candidates():
    text = (
        "Figure 1: The Transformer - model architecture.\n\n"
        "Table 2: The Transformer achieves better BLEU scores.\n\n"
        "| \\\\mathrm{FFN}(x)=\\\\max(0,xW_{1}+b_{1}) | (2) |\n\n"
        "The encoder is composed of a stack of N=6 identical layers."
    )
    assert _statements(text) == ["The encoder is composed of a stack of N=6 identical layers."]
