from bintu.extraction.rag_chunking import split_semantic_chunks

KW = {
    "source_url": "https://x.test/",
    "final_url": "https://x.test/",
    "content_sha256": "0" * 64,
    "extracted_at": "2026-12-16T00:00:00+00:00",
}


def _doc() -> str:
    prose = " ".join(f"Sentence number {i} explains part {i} of the topic." for i in range(60))
    return f"# Doc\n\nIntro text.\n\n## Long\n\n{prose}\n\n## Other\n\nShort section.\n"


def _split(md: str):
    return split_semantic_chunks(md, max_tokens=100, overlap_tokens=0, **KW)


def test_ids_survive_section_inserted_above():
    before = _split(_doc())
    after = _split("## New\n\nFresh section at the top.\n\n" + _doc())
    assert {c.chunk_id for c in before} <= {c.chunk_id for c in after}


def test_ids_are_deterministic():
    assert [c.chunk_id for c in _split(_doc())] == [c.chunk_id for c in _split(_doc())]


def test_identical_chunks_get_distinct_ids():
    md = "# Doc\n\n## A\n\nSame text.\n\n## A\n\nSame text.\n"
    chunks = _split(md)
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_changed_text_changes_only_that_chunk_id():
    base = _split(_doc())
    edited = _split(_doc().replace("Short section.", "Edited section."))
    assert len({c.chunk_id for c in base} - {c.chunk_id for c in edited}) == 1
