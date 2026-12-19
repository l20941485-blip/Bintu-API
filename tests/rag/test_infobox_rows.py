from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RetrievedChunk

INFOBOX = (
    "# Dakar - Wikipedia\nFrom Wikipedia, the free encyclopedia\n"
    "Government\n--- | ---\n• Mayor | Abass Fall ( PASTEF)\n--- | ---\n"
    "Area\n---\n• Founded | 1857\n--- | ---\n"
)
ADMIN = (
    "The commune of Dakar is ruled by a democratically elected municipal "
    "council and a mayor elected by the municipal council."
)
ROW = "• Mayor | Abass Fall ( PASTEF)"


def mk(cid, text, heading, origin="chunk_evidence", quote=""):
    return RetrievedChunk(
        chunk_id=cid, revision_id="r", document_id="d", text=text, score=1.0,
        source_url="https://en.wikipedia.org/wiki/Dakar", final_url=None,
        heading_path=heading, access_labels=("public",),
        quote=quote, citation_origin=origin,
    )


def _svc():
    return object.__new__(RagAnswerService)


def _pick(chunks):
    out = _svc()._select_evidence(chunks, "who is the mayor of Dakar")
    return [s for _, s, _ in out]


def test_role_row_beats_generic_sentence_when_infobox_first():
    info = mk("1", INFOBOX, ("Dakar - Wikipedia",))
    adm = mk("2", ADMIN, ("Dakar - Wikipedia", "Administration"),
             "exact_source_span", ADMIN)
    assert _pick((info, adm)) == [ROW]


def test_role_row_beats_generic_sentence_when_admin_first():
    info = mk("1", INFOBOX, ("Dakar - Wikipedia",))
    adm = mk("2", ADMIN, ("Dakar - Wikipedia", "Administration"),
             "exact_source_span", ADMIN)
    assert _pick((adm, info)) == [ROW]


def test_short_infobox_rows_are_not_headings():
    svc = _svc()
    assert not svc._is_heading_line("• Founded | 1857")
    assert svc._is_heading_line("--- | ---")
    assert "• Founded | 1857" in svc._candidate_statements(INFOBOX)
