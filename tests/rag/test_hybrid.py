import pytest

from bintu.rag.hybrid import (
    best_window_similarity,
    blend_rankings,
    blend_score,
    cosine_similarity,
    split_into_windows,
)


def test_short_text_is_one_window():
    assert split_into_windows("One sentence. Another one.") == ["One sentence. Another one."]


def test_empty_text_has_no_windows():
    assert split_into_windows("   ") == []


def test_windows_respect_limit_and_keep_all_sentences():
    text = " ".join(f"Sentence number {i} ends here." for i in range(40))
    windows = split_into_windows(text, max_chars=120)
    assert len(windows) > 1
    assert all(len(window) <= 120 for window in windows)
    assert " ".join(windows) == text


def test_overlong_sentence_is_hard_split():
    windows = split_into_windows("x" * 250, max_chars=100)
    assert [len(window) for window in windows] == [100, 100, 50]


def test_invalid_window_size_rejected():
    with pytest.raises(ValueError):
        split_into_windows("text", max_chars=0)


def test_cosine_similarity_basics():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0
    with pytest.raises(ValueError):
        cosine_similarity([1.0], [1.0, 0.0])


def test_best_window_similarity_takes_maximum():
    query = [1.0, 0.0]
    assert best_window_similarity(query, [[0.0, 1.0], [1.0, 0.0]]) == pytest.approx(1.0)
    assert best_window_similarity(query, []) is None


def test_blend_score_adds_weighted_keyword():
    assert blend_score(0.6, 0.5, 0.2) == pytest.approx(0.7)
    with pytest.raises(ValueError):
        blend_score(0.6, 0.5, -0.1)


def test_blend_rankings_orders_and_breaks_ties():
    ranked = blend_rankings(
        {"a": 0.70, "b": 0.60, "c": 0.60},
        {"b": 1.0, "c": 1.0, "d": 1.0},
        keyword_weight=0.2,
    )
    assert [chunk_id for chunk_id, _ in ranked] == ["b", "c", "a", "d"]
    assert dict(ranked)["d"] == pytest.approx(0.2)
