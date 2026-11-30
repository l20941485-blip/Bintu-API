import hashlib
from types import SimpleNamespace

from bintu_api.reader.extraction import snapshot_from_document
from bintu_api.reader.service import DocumentSnapshot, ReaderProvenance
from bintu_api.reader.store import SnapshotStore


def _document():
    body = b"<html><body><main><p>Readable content.</p></main></body></html>"
    return SimpleNamespace(
        body=body,
        charset="utf-8",
        final_url="https://example.com/final",
        content_type="text/html; charset=utf-8",
        status=200,
        redirect_count=1,
        fetched_at="2026-11-30T12:00:00+00:00",
    )


def test_snapshot_retains_upstream_provenance():
    document = _document()
    snapshot = snapshot_from_document(
        document,
        requested_url="https://example.com/original",
    )

    assert snapshot.provenance is not None
    assert snapshot.provenance.requested_url == "https://example.com/original"
    assert snapshot.provenance.final_url == "https://example.com/final"
    assert snapshot.provenance.content_type == "text/html; charset=utf-8"
    assert snapshot.provenance.status == 200
    assert snapshot.provenance.redirect_count == 1
    assert snapshot.provenance.bytes_fetched == len(document.body)
    assert snapshot.provenance.content_sha256 == hashlib.sha256(document.body).hexdigest()
    assert snapshot.provenance.fetched_at == "2026-11-30T12:00:00+00:00"


def test_store_returns_same_provenance_on_first_and_continued_pages():
    snapshot = DocumentSnapshot(
        "a" * 100,
        provenance=ReaderProvenance(
            requested_url="https://example.com/original",
            final_url="https://example.com/final",
            fetched_at="2026-11-30T12:00:00+00:00",
        ),
    )
    store = SnapshotStore()

    first = store.create(snapshot, owner="alice", max_tokens=2)
    assert first.provenance is snapshot.provenance

    continued = store.read(first.next_cursor, owner="alice", max_tokens=2)
    assert continued.provenance is snapshot.provenance


def test_snapshot_without_provenance_remains_compatible():
    snapshot = DocumentSnapshot("abc")
    assert snapshot.provenance is None

    store = SnapshotStore()
    result = store.create(snapshot, owner="alice", max_tokens=2)
    assert result.provenance is None
