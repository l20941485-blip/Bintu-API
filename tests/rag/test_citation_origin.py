import asyncio

from bintu.access.models import AccessContext
from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService


from tests.rag.test_answer_citations import make_chunk


class FakeSourceRepository:
    async def get_revision_source_text(self, *, access_context, revision_id):
        return "Use an API key for authentication."


def _chunk(
    text,
    *,
    char_start=None,
    char_end=None,
    quote="",
    citation_origin="chunk_evidence",
):
    return make_chunk(
        "chunk-1",
        text,
        char_start=char_start,
        char_end=char_end,
        quote=quote,
        citation_origin=citation_origin,
    )


def _service():
    return RagAnswerService(
        RagRetrievalService(None),
        revision_source_repository=FakeSourceRepository(),
    )


def _context():
    return AccessContext(
        user_id="user-1",
        organization_id="org-1",
        role="owner",
        permitted_collection_ids=frozenset(),
        permitted_access_labels=frozenset(),
    )


def test_exact_source_span_uses_verified_quote_and_offsets():
    text = "Use an API key for authentication."
    quote = text[7:16]
    service = _service()
    citation = asyncio.run(
        service._to_citation(
            _chunk(
                text,
                char_start=7,
                char_end=16,
                quote=quote,
                citation_origin="exact_source_span",
            ),
            access_context=_context(),
        )
    )

    assert citation.citation_origin == "exact_source_span"
    assert citation.char_start == 7
    assert citation.char_end == 16
    assert citation.quote == quote


def test_chunk_evidence_uses_retrieved_chunk_text():
    text = "Use an API key for authentication."
    service = _service()
    citation = asyncio.run(
        service._to_citation(
            _chunk(
                text,
                char_start=7,
                char_end=16,
                citation_origin="chunk_evidence",
            ),
            access_context=_context(),
        )
    )

    assert citation.citation_origin == "chunk_evidence"
    assert citation.quote == text


def test_bounded_excerpt_uses_bounded_chunk_prefix():
    text = "x" * 500
    service = _service()
    citation = asyncio.run(
        service._to_citation(
            _chunk(text, citation_origin="bounded_excerpt"),
            access_context=_context(),
        )
    )

    assert citation.citation_origin == "bounded_excerpt"
    assert citation.char_start == 0
    assert citation.char_end == 240
    assert citation.quote == text[:240]
