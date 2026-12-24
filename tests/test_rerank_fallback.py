from bintu.rag import rerank


def _reset(monkeypatch):
    monkeypatch.setattr(rerank, "_ranker", None)
    monkeypatch.setattr(rerank, "_failed_until", 0.0)


def test_default_model_scores_numeric(monkeypatch):
    _reset(monkeypatch)
    scores = rerank.score_passages(
        "How many parameters does GPT-3 have?",
        ["GPT-3 has 175 billion parameters.", "The weather is mild in Dakar."],
    )
    assert scores[0] > scores[1]


def test_bad_model_falls_back(monkeypatch):
    _reset(monkeypatch)
    monkeypatch.setattr(rerank, "_MODEL", "ms-marco-DOES-NOT-EXIST")
    assert rerank.score_passages("q", ["a passage"])[0] >= 0.0
