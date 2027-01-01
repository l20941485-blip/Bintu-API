import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.rag import refresh_workflow


class _FakeDetailRepository:
    def __init__(self, _client):
        pass

    async def get_document_details(self, *, owner_identity, document_id):
        assert owner_identity == "user_42"
        assert document_id == "doc_1"
        return {
            "document": {
                "canonical_url": "https://example.com/document",
            },
            "revision": {},
            "access_labels": ["private", "team-a"],
            "chunks": [],
        }


def _make_request():
    return SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                supabase_client=object(),
                rate_limiter=None,
            )
        )
    )


def test_refresh_preserves_existing_access_labels(monkeypatch):
    captured = {}

    async def ingestion(request, settings, canonical_url, **kwargs):
        captured.update(kwargs)
        captured["canonical_url"] = canonical_url
        return SimpleNamespace(
            document=SimpleNamespace(document_id="doc_1"),
            revision_id="rev_2",
            chunks=(),
        )

    monkeypatch.setattr(
        refresh_workflow.StorageFactory,
        "document_details",
        lambda self, _cls=_FakeDetailRepository: _cls(self._client),
    )
    monkeypatch.setattr(refresh_workflow, "ingest_url_to_knowledge_core", ingestion)

    result = asyncio.run(
        refresh_workflow.refresh_user_knowledge(
            request=_make_request(),
            settings=SimpleNamespace(),
            user_id="user_42",
            document_id="doc_1",
        )
    )

    assert result.document.document_id == "doc_1"
    assert captured["canonical_url"] == "https://example.com/document"
    assert captured["owner_identity"] == "user_42"
    assert captured["access_labels"] == ("private", "team-a")


def test_refresh_preserves_empty_access_labels(monkeypatch):
    class _EmptyDetailRepository(_FakeDetailRepository):
        async def get_document_details(self, *, owner_identity, document_id):
            details = await super().get_document_details(
                owner_identity=owner_identity,
                document_id=document_id,
            )
            details["access_labels"] = []
            return details

    captured = {}

    async def ingestion(request, settings, canonical_url, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            document=SimpleNamespace(document_id="doc_1"),
            revision_id="rev_2",
            chunks=(),
        )

    monkeypatch.setattr(
        refresh_workflow.StorageFactory,
        "document_details",
        lambda self, _cls=_EmptyDetailRepository: _cls(self._client),
    )
    monkeypatch.setattr(refresh_workflow, "ingest_url_to_knowledge_core", ingestion)

    asyncio.run(
        refresh_workflow.refresh_user_knowledge(
            request=_make_request(),
            settings=SimpleNamespace(),
            user_id="user_42",
            document_id="doc_1",
        )
    )

    assert captured["access_labels"] == ()


def test_refresh_rejects_missing_document(monkeypatch):
    class _MissingDetailRepository:
        def __init__(self, _client):
            pass

        async def get_document_details(self, *, owner_identity, document_id):
            return None

    monkeypatch.setattr(
        refresh_workflow.StorageFactory,
        "document_details",
        lambda self, _cls=_MissingDetailRepository: _cls(self._client),
    )

    with pytest.raises(HTTPException) as raised:
        asyncio.run(
            refresh_workflow.refresh_user_knowledge(
                request=_make_request(),
                settings=SimpleNamespace(),
                user_id="user_42",
                document_id="missing",
            )
        )

    assert raised.value.status_code == 404
    assert raised.value.detail["code"] == "document_not_found"


def test_refresh_preserves_stored_chunking_settings(monkeypatch):
    captured = {}

    class _ChunkedDetailRepository(_FakeDetailRepository):
        async def get_document_details(self, *, owner_identity, document_id):
            details = await super().get_document_details(
                owner_identity=owner_identity,
                document_id=document_id,
            )
            details["chunking"] = {
                "strategy": "semantic",
                "max_tokens": 800,
                "overlap_tokens": 100,
            }
            return details

    async def ingestion(request, settings, canonical_url, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            document=SimpleNamespace(document_id="doc_1"),
            revision_id="rev_3",
            chunks=(),
        )

    monkeypatch.setattr(
        refresh_workflow.StorageFactory,
        "document_details",
        lambda self, _cls=_ChunkedDetailRepository: _cls(self._client),
    )
    monkeypatch.setattr(refresh_workflow, "ingest_url_to_knowledge_core", ingestion)

    asyncio.run(
        refresh_workflow.refresh_user_knowledge(
            request=_make_request(),
            settings=SimpleNamespace(),
            user_id="user_42",
            document_id="doc_1",
        )
    )

    assert captured["max_tokens"] == 800
    assert captured["overlap_tokens"] == 100


def test_refresh_falls_back_for_legacy_chunking_settings(monkeypatch):
    captured = {}

    class _LegacyDetailRepository(_FakeDetailRepository):
        async def get_document_details(self, *, owner_identity, document_id):
            details = await super().get_document_details(
                owner_identity=owner_identity,
                document_id=document_id,
            )
            details["chunking"] = {
                "strategy": None,
                "max_tokens": None,
                "overlap_tokens": None,
            }
            return details

    async def ingestion(request, settings, canonical_url, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            document=SimpleNamespace(document_id="doc_1"),
            revision_id="rev_4",
            chunks=(),
        )

    monkeypatch.setattr(
        refresh_workflow.StorageFactory,
        "document_details",
        lambda self, _cls=_LegacyDetailRepository: _cls(self._client),
    )
    monkeypatch.setattr(refresh_workflow, "ingest_url_to_knowledge_core", ingestion)

    asyncio.run(
        refresh_workflow.refresh_user_knowledge(
            request=_make_request(),
            settings=SimpleNamespace(),
            user_id="user_42",
            document_id="doc_1",
        )
    )

    assert captured["max_tokens"] == refresh_workflow.DEFAULT_REFRESH_MAX_TOKENS
    assert captured["overlap_tokens"] == refresh_workflow.DEFAULT_REFRESH_OVERLAP_TOKENS
