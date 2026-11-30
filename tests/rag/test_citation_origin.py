from bintu_api.rag.retrieval import RetrievedChunk


def _chunk(text: str, *, char_start=None, char_end=None):
    return RetrievedChunk(
        chunk_id="chunk-1",
        revision_id="revision-1",
        document_id="document-1",
        text=text,
        score=1.0,
        source_url="https://example.com/source",
        final_url="https://example.com/final",
        heading_path=("Intro",),
        access_labels=("docs",),
        char_start=char_start,
        char_end=char_end,
    )


def test_valid_offsets_are_stored_offsets():
    text = "Use an API key for authentication."
    service = _service()
    citation = service._to_citation(_chunk(text, char_start=7, char_end=16))

    assert citation.citation_origin == "stored_offsets"
    assert citation.quote == text[7:16]
    assert citation.char_start == 7
    assert citation.char_end == 16


def test_missing_offsets_use_bounded_excerpt():
    text = "x" * 500
    service = _service()
    citation = service._to_citation(_chunk(text))

    assert citation.citation_origin == "bounded_excerpt"
    assert citation.char_start == 0
    assert citation.char_end == 240
    assert citation.quote == text[:240]


def test_invalid_offsets_use_bounded_excerpt():
    text = "Use an API key."
    service = _service()
    citation = service._to_citation(_chunk(text, char_start=10, char_end=99))

    assert citation.citation_origin == "bounded_excerpt"
    assert citation.char_start == 0
    assert citation.char_end == len(text)
    assert citation.quote == text


def _service():
    from bintu_api.rag.answer import RagAnswerService
    from bintu_api.rag.retrieval import RagRetrievalService

    class NullRepository:
        async def search_chunks(self, **kwargs):
            return []

    return RagAnswerService(RagRetrievalService(NullRepository()))
