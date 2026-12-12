"""Uploads flow through chunking into the ingestion contract with exact spans."""

from __future__ import annotations

import asyncio
import hashlib
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from bintu.access.models import AccessContext
from bintu.documents.workflow import ingest_upload_to_knowledge_core
from tests.documents.test_parsers import make_docx, make_pdf, make_xlsx

CONTEXT = AccessContext(
    user_id="u1",
    organization_id=None,
    role="personal",
    permitted_collection_ids=(),
    permitted_access_labels=(),
)


class Limiter:
    def __init__(self) -> None:
        self.identities: list[str] = []

    def check(self, identity: str) -> None:
        self.identities.append(identity)


class Repo:
    def __init__(self, client) -> None:
        self.client = client


class Service:
    captured = None

    def __init__(self, repository) -> None:
        self.repository = repository

    async def ingest(self, req):
        Service.captured = req
        return SimpleNamespace(revision_id="rev-1", document=SimpleNamespace(document_id="doc-1"), chunks=req.chunks)


_DEFAULT_CLIENT = object()


def make_request(client=_DEFAULT_CLIENT):
    limiter = Limiter()
    state = SimpleNamespace(supabase_client=client, rate_limiter=limiter)
    return SimpleNamespace(app=SimpleNamespace(state=state)), limiter


def run(filename: str, data: bytes, request=None, **kwargs):
    request = request or make_request()[0]
    return asyncio.run(
        ingest_upload_to_knowledge_core(
            request,
            filename=filename,
            data=data,
            access_context=CONTEXT,
            identity="caller-1",
            chunk_repository_cls=Repo,
            ingestion_service_cls=Service,
            **kwargs,
        )
    )


def test_markdown_upload_maps_to_ingestion_request_with_exact_spans() -> None:
    data = b"# Guide\n\nFirst paragraph of the guide.\n\n## Setup\n\nInstall the tool and run it.\n"
    request, limiter = make_request()
    result = run("guide.md", data, request, collection_id="col-1")
    req = Service.captured
    assert req.canonical_url == "upload://guide.md" and req.source_type == "markdown"
    assert req.content_sha256 == hashlib.sha256(data).hexdigest()
    assert req.collection_id == "col-1" and req.access_context is CONTEXT
    assert req.source_text == result.parsed.markdown and limiter.identities == ["caller-1"]
    assert req.chunks
    for chunk in req.chunks:
        assert req.source_text[chunk.char_start : chunk.char_end] == chunk.text


@pytest.mark.parametrize(
    ("filename", "data"),
    [
        ("handbook.docx", make_docx()),
        ("budget.xlsx", make_xlsx()),
        ("paper.pdf", make_pdf(["Hello world from page one", "Second page text here"])),
    ],
)
def test_office_and_pdf_chunks_point_into_source_text(filename: str, data: bytes) -> None:
    run(filename, data)
    req = Service.captured
    assert req.chunks
    for chunk in req.chunks:
        assert 0 <= chunk.char_start < chunk.char_end <= len(req.source_text)
    exact = [c for c in req.chunks if req.source_text[c.char_start : c.char_end] == c.text]
    assert exact, "at least one chunk must be an exact source span"


def test_title_override_and_default() -> None:
    run("notes.txt", b"plain words here", title="  My Notes ")
    assert Service.captured.title == "My Notes"
    run("notes.txt", b"plain words here")
    assert Service.captured.title == "notes"


def test_rejected_document_becomes_http_error() -> None:
    with pytest.raises(HTTPException) as exc:
        run("run.exe", b"MZ")
    assert exc.value.status_code == 415
    assert exc.value.detail["code"] == "unsupported_file_type"


def test_missing_client_is_503_and_bad_chunk_settings_are_422() -> None:
    with pytest.raises(HTTPException) as exc:
        run("a.txt", b"hello there", make_request(client=None)[0])
    assert exc.value.status_code == 503
    with pytest.raises(HTTPException) as exc:
        run("a.txt", b"hello there", max_tokens=100, overlap_tokens=100)
    assert exc.value.status_code == 422


def test_blank_filename_is_rejected() -> None:
    with pytest.raises(HTTPException) as exc:
        run("   ", b"hello there")
    assert exc.value.detail["code"] == "invalid_filename"
