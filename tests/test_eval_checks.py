from evals.checks import (
    abstained,
    answer_has_expected,
    chunks_contiguous,
    normalize,
    span_present,
    verify_span,
)

SRC = "Banjul is the capital.  The mayor is Rohey Lowe."


def test_verify_span_ok():
    s = SRC.index("The mayor")
    assert verify_span(SRC, s, len(SRC), "the mayor is  Rohey Lowe.")


def test_verify_span_mismatch_and_null():
    assert not verify_span(SRC, 0, 5, "Dakar")
    assert not verify_span(SRC, None, None, "Banjul")
    assert not verify_span(SRC, 10, 5, "x")


def test_span_present():
    assert span_present({"char_start": 0, "char_end": 4})
    assert not span_present({"char_start": None, "char_end": 4})


def test_contiguous():
    ok = [{"chunk_id": "a", "char_start": 0, "char_end": 5}, {"chunk_id": "b", "char_start": 5, "char_end": 9}]
    bad = [{"chunk_id": "a", "char_start": 0, "char_end": 6}, {"chunk_id": "b", "char_start": 5, "char_end": 9}]
    assert chunks_contiguous(ok) == []
    assert chunks_contiguous(bad)


def test_answer_and_abstain():
    assert answer_has_expected("The Mayor is Rohey Lowe", ["rohey lowe"])
    assert abstained({"status": "insufficient_evidence"})
    assert not abstained({"status": "ok"})
    assert normalize(" A\u00a0 b ") == "a b"
