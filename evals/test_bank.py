from evals.bank import BANK, label, summary


def _row(n, **kw):
    base = {"id": f"bank-q{n:02d}", "http": 200, "abstained": False,
            "answer_ok": True, "citation_present": True}
    return {**base, **kw}


def test_labels():
    assert label(_row(1)) == "success"
    assert label(_row(1, citation_present=False)) == "partial"
    assert label(_row(1, abstained=True, answer_ok=False)) == "abstention"
    assert label(_row(1, answer_ok=False)) == "review"
    assert label(_row(19, abstained=True)) == "success"
    assert label(_row(19)) == "failure"


def test_summary_metrics_and_targets():
    rows = [_row(n) for n in range(1, 19)]
    rows[0] = _row(1, abstained=True, answer_ok=False)
    s = summary(rows)
    assert round(s["overall_q1_q18"]) == 94
    assert round(s["conceptual_q1_q8"]) == 88
    assert round(s["abstention_on_answerable"]) == 6
    assert all(s["meets"].values())


def test_bank_shape():
    assert len(BANK) == 20
    assert next(c for c in BANK if c["id"] == "bank-q20")["needs_review"] is True
    assert next(c for c in BANK if c["id"] == "bank-q19")["expect_abstain"] is True
