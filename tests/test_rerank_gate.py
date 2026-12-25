import pytest

from bintu.rag import rerank


def test_busy_gate_raises_rerank_busy():
    assert rerank._gate.acquire(blocking=False)
    try:
        with pytest.raises(rerank.RerankBusy):
            rerank.score_passages("gate-test-query", ["gate test passage text"])
    finally:
        rerank._gate.release()


def test_cached_scores_do_not_load_model(monkeypatch):
    def boom():
        raise AssertionError("model should not be used")

    monkeypatch.setattr(rerank, "_get_ranker", boom)
    query, passage = "cache-test-query", "cache test passage text"
    rerank._SCORE_CACHE[(rerank._MODEL, query, passage)] = 0.42
    try:
        assert rerank.score_passages(query, [passage]) == [0.42]
    finally:
        rerank._SCORE_CACHE.pop((rerank._MODEL, query, passage), None)
