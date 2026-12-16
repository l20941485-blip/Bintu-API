"""Semantic chunk offsets, when reported, are exact slices of the source."""

from __future__ import annotations

import unittest

from bintu.extraction.rag_chunking import split_semantic_chunks

SENTENCES = " ".join(
    f"Sentence number {i} explains part {i} of the topic in detail." for i in range(60)
)
SOURCES = {
    "single_newline": f"# Guide\nShort intro paragraph for the page.\n## Long\n{SENTENCES}\n",
    "blank_lines": f"# Guide\n\nShort intro paragraph for the page.\n\n## Long\n\n{SENTENCES}\n",
}


class SplitSpanTests(unittest.TestCase):
    def test_split_sections_are_exact_slices(self) -> None:
        for name, source in SOURCES.items():
            with self.subTest(name):
                chunks = split_semantic_chunks(source, max_tokens=100)
                self.assertGreater(len(chunks), 3)
                for chunk in chunks:
                    self.assertIsNotNone(chunk.char_start)
                    self.assertEqual(source[chunk.char_start : chunk.char_end], chunk.text)
                    self.assertEqual(chunk.text, chunk.text.strip())
                self.assertNotIn("Long Sentence", " ".join(c.text for c in chunks))

    def test_overlapped_chunks_are_exact_or_unlocated(self) -> None:
        source = SOURCES["single_newline"]
        chunks = split_semantic_chunks(source, max_tokens=100, overlap_tokens=20)
        located = 0
        for chunk in chunks:
            if chunk.char_start is None:
                self.assertIsNone(chunk.char_end)
                continue
            located += 1
            self.assertEqual(source[chunk.char_start : chunk.char_end], chunk.text)
        self.assertGreater(located, 0)
