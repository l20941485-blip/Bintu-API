from bintu_api.rag.answer import RagAnswerService
from bintu_api.rag.retrieval import RagRetrievalService, RetrievedChunk


def _chunk(
    text: str,
    *,
    char_start=None,
    char_end=None,
    quote="",
    citation_origin="chunk_evidence",
):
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
        quote=quote,
        citation_origin=citation_origin,
    )


def _service():
    class NullRepository:
        async def search_chunks(self, **kwargs):
            return []

    return RagAnswerService(RagRetrievalService(NullRepository()))


def test_exact_source_span_uses_verified_quote_and_offsets():
    text = "Use an API key for authentication."
    quote = text[7:16]
    service = _service()
    citation = service._to_citation(
        _chunk(
            text,
            char_start=7,
            char_end=16,
            quote=quote,
            citation_origin="exact_source_span",
        )
    )

    assert citation.citation_origin == "exact_source_span"
    assert citation.quote == quote
    assert citation.char_start == 7
    assert citation.char_end == 16


def test_chunk_evidence_uses_retrieved_chunk_text():
    text = "Use an API key for authentication."
    service = _service()
    citation = service._to_citation(
        _chunk(
            text,
            char_start=7,
            char_end=16,
            citation_origin="chunk_evidence",
        )
    )

    assert citation.citation_origin == "chunk_evidence"
    assert citation.quote == text
    assert citation.char_start == 7
    assert citation.char_end == 16


def test_bounded_excerpt_uses_bounded_chunk_prefix():
    text = "x" * 500
    service = _service()
    citation = service._to_citation(
        _chunk(text, citation_origin="bounded_excerpt")
    )

    assert citation.citation_origin == "bounded_excerpt"
    assert citation.char_start == 0
    assert citation.char_end == 240
    assert citation.quote == text[:240]
