from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/floor", tags=["Floor"])

_FLOOR_SOURCE_TYPE = "floor"


class FloorSaveRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=20000)


class FloorChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    item_id: str | None = None


def _get_supabase_client(request: Request) -> Any:
    client = getattr(request.app.state, "supabase_client", None)
    if client is None:
        raise HTTPException(
            status_code=503,
            detail="Supabase client is not configured or unavailable",
        )
    return client


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


async def _load_floor_items(client: Any) -> list[dict[str, str]]:
    docs_res = (
        await client.table("documents")
        .select("document_id,title,created_at")
        .eq("source_type", _FLOOR_SOURCE_TYPE)
        .order("created_at", desc=True)
        .execute()
    )
    docs: list[dict[str, Any]] = getattr(docs_res, "data", None) or []
    if not docs:
        return []

    doc_ids = [str(d["document_id"]) for d in docs if d.get("document_id")]
    chunks_res = (
        await client.table("rag_chunks")
        .select("document_id,text,chunk_index")
        .in_("document_id", doc_ids)
        .order("chunk_index", desc=False)
        .execute()
    )
    chunks: list[dict[str, Any]] = getattr(chunks_res, "data", None) or []

    content_by_doc: dict[str, list[str]] = {}
    for ch in chunks:
        doc_id = str(ch.get("document_id") or "")
        text = str(ch.get("text") or "")
        if doc_id:
            content_by_doc.setdefault(doc_id, []).append(text)

    items: list[dict[str, str]] = []
    for doc in docs:
        doc_id = str(doc["document_id"])
        items.append(
            {
                "id": doc_id,
                "title": str(doc.get("title") or ""),
                "content": "\n".join(content_by_doc.get(doc_id, [])),
                "created_at": str(doc.get("created_at") or ""),
            }
        )
    return items


@router.get("/kb")
async def list_floor_kb(request: Request) -> dict:
    client = _get_supabase_client(request)
    items = await _load_floor_items(client)
    return {"items": items, "count": len(items)}


@router.post("/kb")
async def save_floor_kb(payload: FloorSaveRequest, request: Request) -> dict:
    client = _get_supabase_client(request)
    title = payload.title.strip()
    content = payload.content.strip()
    now_iso = datetime.now(timezone.utc).isoformat()
    doc_id = str(uuid4())
    revision_id = str(uuid4())
    chunk_id = f"{doc_id}:0"
    canonical_url = f"floor://{doc_id}"
    content_hash = _sha256_text(content)

    doc_row = {
        "document_id": doc_id,
        "canonical_url": canonical_url,
        "source_type": _FLOOR_SOURCE_TYPE,
        "title": title,
        "visibility": "public",
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    rev_row = {
        "revision_id": revision_id,
        "document_id": doc_id,
        "source_url": canonical_url,
        "final_url": canonical_url,
        "content_sha256": content_hash,
        "content_fingerprint": content_hash[:16],
        "extracted_at": now_iso,
        "status": "active",
        "created_at": now_iso,
    }
    chunk_row = {
        "chunk_id": chunk_id,
        "revision_id": revision_id,
        "document_id": doc_id,
        "chunk_index": 0,
        "chunk_strategy": "floor",
        "text": content,
        "chunk_sha256": content_hash,
        "source_url": canonical_url,
        "final_url": canonical_url,
        "content_sha256": content_hash,
        "extracted_at": now_iso,
        "created_at": now_iso,
    }

    await client.table("documents").insert(doc_row).execute()
    await client.table("document_revisions").insert(rev_row).execute()
    await client.table("rag_chunks").insert(chunk_row).execute()

    return {
        "item": {
            "id": doc_id,
            "title": title,
            "content": content,
            "created_at": now_iso,
        }
    }


@router.delete("/kb/{item_id}")
async def delete_floor_kb_item(item_id: str, request: Request) -> dict:
    client = _get_supabase_client(request)
    existing = await _load_floor_items(client)
    if not any(item["id"] == item_id for item in existing):
        raise HTTPException(status_code=404, detail="Floor item not found")

    await client.table("rag_chunks").delete().eq("document_id", item_id).execute()
    await client.table("document_revisions").delete().eq("document_id", item_id).execute()
    await (
        client.table("documents")
        .delete()
        .eq("document_id", item_id)
        .eq("source_type", _FLOOR_SOURCE_TYPE)
        .execute()
    )

    remaining = await _load_floor_items(client)
    return {"deleted": item_id, "count": len(remaining)}


@router.delete("/kb")
async def clear_floor_kb(request: Request) -> dict:
    client = _get_supabase_client(request)
    existing = await _load_floor_items(client)
    doc_ids = [item["id"] for item in existing]
    if doc_ids:
        await client.table("rag_chunks").delete().in_("document_id", doc_ids).execute()
        await client.table("document_revisions").delete().in_("document_id", doc_ids).execute()
        await (
            client.table("documents")
            .delete()
            .in_("document_id", doc_ids)
            .eq("source_type", _FLOOR_SOURCE_TYPE)
            .execute()
        )
    return {"cleared": True, "count": 0}


@router.post("/chat")
async def chat_floor_kb(payload: FloorChatRequest, request: Request) -> dict:
    client = _get_supabase_client(request)
    items = await _load_floor_items(client)
    candidates = (
        [i for i in items if i["id"] == payload.item_id]
        if payload.item_id
        else items
    )
    if not candidates:
        return {
            "answer": "Your knowledge floor is empty. Save a note first.",
            "matches": [],
        }

    query_tokens = {
        t for t in re.findall(r"\w+", payload.query.lower()) if len(t) > 1
    }
    scored: list[tuple[int, dict[str, str]]] = []
    for item in candidates:
        haystack = f"{item['title']} {item['content']}".lower()
        hits = sum(1 for tok in query_tokens if tok in haystack)
        if hits > 0:
            scored.append((hits, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        return {
            "answer": "No matching entry found in your saved notes.",
            "matches": [],
        }

    top_item = scored[0][1]
    return {
        "answer": top_item["content"],
        "matches": [
            {"id": item["id"], "title": item["title"], "score": score}
            for score, item in scored[:3]
        ],
    }
