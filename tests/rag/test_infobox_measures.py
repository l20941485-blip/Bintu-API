from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RetrievedChunk

INFOBOX = (
    "# Dakar - Wikipedia\n"
    "Area\n--- | ---\n"
    "• Capital city | 79.83 km^2^ (30.82 sq mi)\n"
    "• Metro | 535 km^2^ (207 sq mi)\n--- | ---\n"
    "Population (2023 Census)\n--- | ---\n"
    "• Capital city | 1,278,469\n"
    "• Metro | 4,004,427\n"
    "• Density | 16,010/km^2^ (41,480/sq mi)\n"
)
AREA_ROW = "• Capital city | 79.83 km^2^ (30.82 sq mi)"
POP_ROW = "• Capital city | 1,278,469"
DENSITY_ROW = "• Density | 16,010/km^2^ (41,480/sq mi)"


def _svc():
    return object.__new__(RagAnswerService)


def _chunk():
    return RetrievedChunk(
        chunk_id="c1", revision_id="r", document_id="d", text=INFOBOX,
        score=1.0, source_url="https://en.wikipedia.org/wiki/Dakar",
        final_url=None, heading_path=("Dakar - Wikipedia",),
        access_labels=("public",), quote="", citation_origin="chunk_evidence",
    )


def test_row_group_is_nearest_header():
    svc = _svc()
    assert svc._row_group(INFOBOX, AREA_ROW) == "Area"
    assert svc._row_group(INFOBOX, POP_ROW) == "Population (2023 Census)"


def test_statement_measure_uses_unit_then_group():
    svc = _svc()
    assert svc._statement_measure(INFOBOX, AREA_ROW) == "area"
    assert svc._statement_measure(INFOBOX, POP_ROW) == "population"
    assert svc._statement_measure(INFOBOX, DENSITY_ROW) == "density"


def test_population_query_rejects_area_row():
    svc = _svc()
    terms = svc._query_terms("what is the population of Dakar")
    assert svc._measure_compatible(INFOBOX, POP_ROW, terms)
    assert not svc._measure_compatible(INFOBOX, AREA_ROW, terms)


def test_area_query_rejects_population_row():
    svc = _svc()
    terms = svc._query_terms("what is the area of Dakar")
    assert svc._measure_compatible(INFOBOX, AREA_ROW, terms)
    assert not svc._measure_compatible(INFOBOX, POP_ROW, terms)


def test_selection_never_returns_the_wrong_measure():
    svc = _svc()
    pop = [s for _, s, _ in svc._select_evidence((_chunk(),), "what is the population of Dakar")]
    area = [s for _, s, _ in svc._select_evidence((_chunk(),), "what is the area of Dakar")]
    assert AREA_ROW not in pop
    assert POP_ROW not in area


METRO_POP_ROW = "• Metro | 4,004,427"
METRO_AREA_ROW = "• Metro | 535 km^2^ (207 sq mi)"


def _picked(query):
    return [s for _, s, _ in _svc()._select_evidence((_chunk(),), query)]


def test_population_query_selects_a_population_row():
    picked = _picked("what is the population of Dakar")
    assert POP_ROW in picked or METRO_POP_ROW in picked
    assert AREA_ROW not in picked and METRO_AREA_ROW not in picked
    assert DENSITY_ROW not in picked


def test_area_query_selects_an_area_row():
    picked = _picked("what is the area of Dakar")
    assert AREA_ROW in picked or METRO_AREA_ROW in picked
    assert POP_ROW not in picked and METRO_POP_ROW not in picked


import asyncio

from bintu.rag.retrieval import RagRetrievalService

SOURCE_PREFIX = "Intro paragraph.\n\n"
SOURCE = SOURCE_PREFIX + INFOBOX


class _Repo:
    def __init__(self, chunks):
        self._chunks = chunks

    async def search_chunks(self, *, query, limit, access_labels, owner_identity, document_id=None):
        return self._chunks[:limit]


class _Source:
    async def get_revision_source_text(self, *, access_context, revision_id):
        return SOURCE


def _exact_chunk():
    return RetrievedChunk(
        chunk_id="c1", revision_id="r", document_id="d", text=INFOBOX,
        score=1.0, source_url="https://en.wikipedia.org/wiki/Dakar",
        final_url=None, heading_path=("Dakar - Wikipedia",),
        access_labels=("public",), quote=INFOBOX,
        char_start=len(SOURCE_PREFIX), char_end=len(SOURCE),
        citation_origin="exact_source_span",
    )


def _answer(query):
    service = RagAnswerService(
        RagRetrievalService(_Repo([_exact_chunk()])),
        revision_source_repository=_Source(),
    )
    return asyncio.run(service.answer(query=query))


def test_population_citation_is_the_population_row_with_exact_offsets():
    result = _answer("what is the population of Dakar")
    assert result.citations
    for c in result.citations:
        assert SOURCE[c.char_start : c.char_end] == c.quote
        assert "79.83" not in c.quote and "535 km" not in c.quote
        assert "1,278,469" in c.quote or "4,004,427" in c.quote
        assert c.verification_status == "verified"


def test_area_citation_is_the_area_row_with_exact_offsets():
    result = _answer("what is the area of Dakar")
    assert result.citations
    for c in result.citations:
        assert SOURCE[c.char_start : c.char_end] == c.quote
        assert "1,278,469" not in c.quote and "4,004,427" not in c.quote
        assert "79.83" in c.quote or "535 km" in c.quote


MAYOR_ROW = "• Mayor | Ada Quill"
MAYOR_FIRST = "Government\n--- | ---\n" + MAYOR_ROW + "\n--- | ---\n" + INFOBOX


def _chunk_with(text):
    c = _chunk()
    return RetrievedChunk(
        chunk_id=c.chunk_id, revision_id=c.revision_id, document_id=c.document_id,
        text=text, score=c.score, source_url=c.source_url, final_url=None,
        heading_path=c.heading_path, access_labels=c.access_labels,
        quote="", citation_origin="chunk_evidence",
    )


def test_unrelated_row_is_not_compatible_with_a_measure_question():
    svc = _svc()
    terms = svc._query_terms("what is the population of Dakar")
    assert not svc._measure_compatible(MAYOR_FIRST, MAYOR_ROW, terms)


def test_first_unrelated_row_never_answers_a_measure_question():
    for query, expected in (
        ("what is the population of Dakar", POP_ROW),
        ("what is the area of Dakar", AREA_ROW),
    ):
        picked = [s for _, s, _ in _svc()._select_evidence((_chunk_with(MAYOR_FIRST),), query)]
        assert MAYOR_ROW not in picked
        assert expected in picked


def test_people_and_inhabitants_alias_to_population():
    svc = _svc()
    assert svc._terms("people") == svc._terms("population")
    assert svc._terms("inhabitants") == svc._terms("population")
    assert svc._terms("resident") != svc._terms("population")


def test_exclusion_clause_is_parsed():
    svc = _svc()
    excluded, noun = svc._exclusion_terms(
        "Which other regions besides eu-west can be chosen?"
    )
    assert excluded == svc._terms("eu west")
    assert noun == svc._terms("regions")
    assert svc._exclusion_terms("Which regions are available?") == (
        frozenset(), frozenset(),
    )


def test_excluded_value_and_nounless_statements_are_not_answers():
    svc = _svc()
    excluded, noun = svc._exclusion_terms(
        "Which other regions besides eu-west can be chosen?"
    )
    ok = svc._respects_exclusion
    assert not ok("The default region is eu-west.", excluded, noun)
    assert not ok("Data residency is selected per workspace.", excluded, noun)
    assert ok("Other regions are us-east and ap-south.", excluded, noun)
    assert ok("Anything at all.", frozenset(), frozenset())
