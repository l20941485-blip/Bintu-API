import pytest

from bintu.extraction.summarizer import build_extractive_summary
from bintu.extraction.summary_quality import evaluate_extractive_summary

ENGLISH_MARKDOWN = """# Guide

Bintu extracts clean Markdown and preserves source context.

The extraction service supports deterministic caching.

It also returns source offsets for selected sentences.
"""

FRENCH_MARKDOWN = """# Guide

Bintu extrait du Markdown propre et prÃ©serve le contexte source.

Le service dâ€™extraction prend en charge la mise en cache dÃ©terministe.

Il renvoie Ã©galement les dÃ©calages source des phrases sÃ©lectionnÃ©es.
"""

CHINESE_MARKDOWN = """# æŒ‡å—

Bintu æå–å¹²å‡€çš„ Markdown å¹¶ä¿ç•™æ¥æºä¸Šä¸‹æ–‡ã€‚

æå–æœåŠ¡æ”¯æŒç¡®å®šæ€§ç¼“å­˜ã€‚

å®ƒè¿˜ä¼šè¿”å›žæ‰€é€‰å¥å­çš„æ¥æºåç§»é‡ã€‚
"""

CODE_MARKDOWN = """# Guide

Bintu extracts clean Markdown and preserves source context.

```python
print("This implementation detail must not become a summary sentence.")
```

The extraction service supports deterministic caching.
"""


@pytest.mark.parametrize(
    ("markdown", "minimum_coverage"),
    [
        (ENGLISH_MARKDOWN, 0.5),
        (FRENCH_MARKDOWN, 0.5),
        (CHINESE_MARKDOWN, 0.5),
        (CODE_MARKDOWN, 0.5),
    ],
)
def test_key_sentences_meet_baseline_quality(
    markdown: str,
    minimum_coverage: float,
):
    summary = build_extractive_summary(
        markdown,
        mode="key_sentences",
        sentence_count=2,
    )
    report = evaluate_extractive_summary(markdown, summary)

    assert summary.returned_sentence_count == 2
    assert report["faithful"] is True
    assert report["source_order_preserved"] is True
    assert report["coverage"] >= minimum_coverage
    assert report["redundancy"] < 0.85
    assert report["coherence"] == 1.0


def test_code_heavy_document_excludes_fenced_content():
    summary = build_extractive_summary(
        CODE_MARKDOWN,
        mode="key_sentences",
        sentence_count=2,
    )

    assert all(
        "implementation detail" not in sentence.text.lower()
        for sentence in summary.sentences
    )
