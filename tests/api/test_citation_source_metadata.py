import asyncio
from types import SimpleNamespace

from bintu.api.routes.rag import _citation_source_metadata


class _Query:
    def __init__(self, rows):
        self.rows = rows

    def select(self, *args, **kwargs):
        return self

    def in_(self, *args, **kwargs):
        return self

    async def execute(self):
        return SimpleNamespace(data=self.rows)


class _Client:
    def __init__(self, rows):
        self.rows = rows

    def table(self, name):
        assert name == "documents"
        return _Query(self.rows)


class _BrokenClient:
    def table(self, name):
        raise RuntimeError("database unavailable")


def _request(client):
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(supabase_client=client)))


def _answer(*document_ids):
    return SimpleNamespace(
        citations=[SimpleNamespace(document_id=doc_id) for doc_id in document_ids]
    )


def test_returns_metadata_only_for_documents_that_have_it() -> None:
    rows = [
        {"document_id": "d1", "source_metadata": {"doi": "10.1000/xyz123", "year": 2021}},
        {"document_id": "d2", "source_metadata": None},
    ]
    result = asyncio.run(_citation_source_metadata(_request(_Client(rows)), _answer("d1", "d2", "d1")))
    assert result == {"d1": {"doi": "10.1000/xyz123", "year": 2021}}


def test_no_citations_skips_the_lookup() -> None:
    assert asyncio.run(_citation_source_metadata(_request(None), _answer())) == {}


def test_database_failure_never_breaks_an_answer() -> None:
    assert asyncio.run(_citation_source_metadata(_request(_BrokenClient()), _answer("d1"))) == {}
