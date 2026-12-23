"""Retrieval evaluation harness for the Bintu RAG knowledge core.

Ingests a small fixture corpus into a throwaway PostgreSQL + pgvector database,
then scores keyword, vector, and hybrid retrieval at several cutoffs.

Arms (re-labeled per the task):
- ``keyword``: pure keyword search via ``search_authorized_rag_chunks``.
- ``vector``: hybrid via ``search_authorized_rag_chunks_hybrid`` with
  ``p_keyword_weight = 0`` (pure vector ranking; confirmed from the SQL:
  the keyword term becomes ``0 * kw``, so ranking is by cosine only).
- ``hybrid``: same hybrid function with the default ``p_keyword_weight = 0.2``.
- Additionally a keyword-weight sweep (0, 0.2, 0.5, 1.0) is reported; the sweep
  labels are ``vector`` for weight 0 and ``hybrid@kw=<w>`` for others.

Required environment:
    BINTU_EVAL_DATABASE_URL  PostgreSQL DSN for the throwaway database.
                            Migrations are applied if the schema is missing.
Optional:
    BINTU_EVAL_BASELINE      Path to baseline.json (default eval/baseline.json).
    BINTU_EVAL_TOLERANCE     Allowed recall@5 hybrid drop vs baseline (default 0.05).
    BINTU_EVAL_QUICK         When set, runs only the tiny 3-question subset.

This file never connects to a remote or production database. Point
BINTU_EVAL_DATABASE_URL at a throwaway local Postgres with pgvector installed.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg2
import yaml
from psycopg2.extras import Json

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = Path(__file__).resolve().parent
CORPUS_DIR = EVAL_DIR / "corpus"
QUESTIONS_PATH = EVAL_DIR / "questions.yaml"
BASELINE_PATH = EVAL_DIR / "baseline.json"
RESULTS_DIR = EVAL_DIR / "results"
MIGRATIONS_DIR = REPO_ROOT / "supabase" / "migrations"
COMPAT_SHIM = REPO_ROOT / "standalone" / "bootstrap" / "00_supabase_compat.sql"

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_KS = (1, 3, 5, 10)
DEFAULT_KW_WEIGHTS = (0, 0.2, 0.5, 1.0)
DEFAULT_TOLERANCE = 0.05
# A fixed evaluation identity so runs are reproducible and isolated per organization.
EVAL_ORG = "00000000-0000-0000-0000-00000000e0a0"
EVAL_USER = "00000000-0000-0000-0000-00000000e0a1"
EVAL_COLLECTION = "00000000-0000-0000-0000-00000000e0a2"


class HarnessError(RuntimeError):
    pass


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


@dataclass(frozen=True)
class RelevantDoc:
    doc: str
    substring: str


@dataclass(frozen=True)
class Question:
    id: str
    type: str
    question: str
    relevant: tuple[RelevantDoc, ...]


def load_questions(path: Path) -> list[Question]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    questions: list[Question] = []
    for item in raw["questions"]:
        relevant = tuple(
            RelevantDoc(doc=entry["doc"], substring=entry["substring"])
            for entry in item.get("relevant") or []
        )
        questions.append(
            Question(
                id=item["id"],
                type=item["type"],
                question=item["question"],
                relevant=relevant,
            )
        )
    return questions


def load_corpus(directory: Path) -> list[dict[str, str]]:
    docs: list[dict[str, str]] = []
    for path in sorted(directory.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        docs.append(
            {
                "id": path.stem,
                "title": path.stem.replace("_", " ").capitalize(),
                "text": text,
            }
        )
    return docs


# ---------------------------------------------------------------------------
# Database setup
# ---------------------------------------------------------------------------


def _connect(dsn: str) -> psycopg2.extensions.connection:
    conn = psycopg2.connect(dsn)
    # Set the JWT role claim so the compat shim's auth.role() returns
    # 'service_role', which is required for the ingest RPC's permission
    # check (auth.role() <> 'service_role'). This mirrors what the
    # standalone/bootstrap/00_supabase_compat.sql does via SQL
    # SET request.jwt.claim.role = 'service_role'.
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("SET request.jwt.claim.role = 'service_role'")
    conn.autocommit = False
    return conn


def _migrations_applied(conn: psycopg2.extensions.connection) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT to_regclass('public.rag_chunks'), to_regclass('public.rag_chunk_embeddings')"
        )
        chunks, embeddings = cur.fetchone()
        return chunks is not None and embeddings is not None


def apply_migrations(dsn: str, *, apply_shim: bool) -> list[str]:
    """Apply the Supabase-compat shim (if available) and all migrations in order."""
    applied: list[str] = []
    with _connect(dsn) as conn:
        if _migrations_applied(conn):
            return applied
        with conn.cursor() as cur:
            if apply_shim and COMPAT_SHIM.exists():
                cur.execute(COMPAT_SHIM.read_text(encoding="utf-8"))
                applied.append(COMPAT_SHIM.name)
            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                cur.execute(path.read_text(encoding="utf-8"))
                applied.append(path.name)
        conn.commit()
    return applied


# ---------------------------------------------------------------------------
# Ingestion and retrieval (thin wrappers around the production RPCs)
# ---------------------------------------------------------------------------


def _naive_chunk(text: str, source_url: str, content_sha: str) -> list[dict[str, Any]]:
    paragraphs = [p.strip() for p in __import__("re").split(r"\n\s*\n", text) if p.strip()]
    chunks = []
    for index, para in enumerate(paragraphs or [text]):
        chunks.append(
            {
                "chunk_id": f"{source_url}::{index}",
                "chunk_index": index,
                "chunk_strategy": "eval-naive",
                "text": para,
                "heading_path": [],
                "char_start": None,
                "char_end": None,
                "source_url": source_url,
                "content_sha256": content_sha,
            }
        )
    return chunks


CHUNKER_COUNTS: dict[str, int] = {}
FALLBACK_REASONS: list[str] = []


def _count_chunks(chunks: list[dict[str, Any]]) -> None:
    for c in chunks:
        key = str(c.get("chunk_strategy"))
        CHUNKER_COUNTS[key] = CHUNKER_COUNTS.get(key, 0) + 1


def _fallback(reason: str, text: str, source_url: str, content_sha: str) -> list[dict[str, Any]]:
    import sys as _sys

    if reason not in FALLBACK_REASONS and len(FALLBACK_REASONS) < 5:
        FALLBACK_REASONS.append(reason)
        print(f"WARNING: chunker fell back to eval-naive: {reason}", file=_sys.stderr)
    chunks = _naive_chunk(text, source_url, content_sha)
    _count_chunks(chunks)
    return chunks


def _chunk_payloads(text: str, source_url: str, content_sha: str) -> list[dict[str, Any]]:
    try:
        from bintu.extraction.rag_chunking import chunk_markdown, make_chunk_id
    except Exception as exc:
        return _fallback(f"import failed: {exc!r}", text, source_url, content_sha)

    try:
        chunks = chunk_markdown(text, source_url=source_url)
    except TypeError:
        try:
            chunks = chunk_markdown(text)
        except Exception as exc:
            return _fallback(f"chunk_markdown failed: {exc!r}", text, source_url, content_sha)
    except Exception as exc:
        return _fallback(f"chunk_markdown failed: {exc!r}", text, source_url, content_sha)

    payloads = []
    for chunk in chunks:
        chunk_id = getattr(chunk, "chunk_id", None) or make_chunk_id(
            source_url=source_url,
            content_sha256=getattr(chunk, "content_sha256", None) or content_sha,
            chunk_strategy=getattr(chunk, "chunk_strategy", "semantic"),
            chunk_index=getattr(chunk, "index", 0),
        )
        payloads.append(
            {
                "chunk_id": chunk_id,
                "chunk_index": getattr(chunk, "index", 0),
                "chunk_strategy": getattr(chunk, "chunk_strategy", "semantic"),
                "text": chunk.text,
                "heading_path": list(getattr(chunk, "heading_path", []) or []),
                "char_start": getattr(chunk, "char_start", None),
                "char_end": getattr(chunk, "char_end", None),
                "source_url": getattr(chunk, "source_url", None) or source_url,
                "content_sha256": getattr(chunk, "content_sha256", None) or content_sha,
            }
        )
    if not payloads:
        return _fallback("chunker returned no chunks", text, source_url, content_sha)
    _count_chunks(payloads)
    return payloads


def _document_id_for_source(conn: psycopg2.extensions.connection, source_url: str) -> str:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT document_id FROM public.documents WHERE canonical_url = %s",
            (source_url,),
        )
        row = cur.fetchone()
    if not row:
        raise HarnessError(f"document not found for source_url={source_url}")
    return str(row[0])


def seed_eval_identity(conn: psycopg2.extensions.connection) -> None:
    """Create the eval user, organization, membership and collection (idempotent)."""
    with conn.cursor() as cur:
        cur.execute("INSERT INTO auth.users (id) VALUES (%s) ON CONFLICT (id) DO NOTHING", (EVAL_USER,))
        cur.execute("INSERT INTO public.users (id) VALUES (%s) ON CONFLICT (id) DO NOTHING", (EVAL_USER,))
        cur.execute(
            "INSERT INTO public.organizations (id, name, created_by) VALUES (%s, %s, %s) ON CONFLICT (id) DO NOTHING",
            (EVAL_ORG, "retrieval-eval", EVAL_USER),
        )
        cur.execute(
            "INSERT INTO public.organization_members (organization_id, user_id, role) VALUES (%s, %s, 'owner') ON CONFLICT DO NOTHING",
            (EVAL_ORG, EVAL_USER),
        )
        cur.execute(
            "INSERT INTO public.collections (id, organization_id, name) VALUES (%s, %s, %s) ON CONFLICT (id) DO NOTHING",
            (EVAL_COLLECTION, EVAL_ORG, "retrieval-eval"),
        )
    conn.commit()


def ingest_documents(
    conn: psycopg2.extensions.connection,
    docs: Sequence[dict[str, str]],
) -> dict[str, str]:
    """Ingest each document through the production RPC and store hybrid embeddings."""
    from bintu.rag.embedding import FastEmbedEmbedder
    from bintu.rag.hybrid import split_into_windows

    seed_eval_identity(conn)
    embedder = FastEmbedEmbedder()
    ingested: dict[str, str] = {}
    for doc in docs:
        doc_id = doc["id"]
        source_url = f"https://eval.local/{doc_id}.md"
        content_sha = hashlib.sha256(doc["text"].encode("utf-8")).hexdigest()
        payloads = _chunk_payloads(doc["text"], source_url, content_sha)
        for _c in payloads:
            _c.setdefault("chunk_sha256", hashlib.sha256(_c["text"].encode("utf-8")).hexdigest())
            _c.setdefault("section_path", " > ".join(_c.get("heading_path") or []) or None)
            _c.setdefault("final_url", source_url)
            _c.setdefault("content_fingerprint", content_sha)
            _c.setdefault("extracted_at", "2026-01-01T00:00:00+00:00")
            _c.setdefault("access_labels", [])
            _c.setdefault("quote", "")
            _c.setdefault("citation_origin", "chunk_evidence")
        document = {
            "canonical_url": source_url,
            "title": doc["title"],
            "source_type": "eval",
            "owner_user_id": EVAL_USER,
            "organization_id": EVAL_ORG,
            "collection_id": EVAL_COLLECTION,
            "visibility": "organization",
        }
        revision = {
            "source_url": source_url,
            "final_url": source_url,
            "content_sha256": content_sha,
            "content_fingerprint": content_sha,
            "extracted_at": datetime.now(UTC).isoformat(),
            "language": "en",
            "status": "active",
            "chunk_strategy": "semantic",
            "chunk_max_tokens": None,
            "chunk_overlap_tokens": None,
            "source_text": doc["text"],
        }
        with conn.cursor() as cur:
            cur.execute(
                "SELECT public.ingest_bintu_rag_revision(%s::jsonb, %s::jsonb, %s::jsonb)",
                (Json(document), Json(revision), Json(payloads)),
            )
            cur.fetchone()
        conn.commit()

        embedding_rows: list[tuple[str, str, int, str, str]] = []
        for payload in payloads:
            chunk_sha = payload["chunk_sha256"]
            heading = " > ".join(payload.get("heading_path") or ())
            for window_index, window in enumerate(split_into_windows(payload["text"])):
                embedding_rows.append(
                    (
                        source_url,
                        payload["chunk_id"],
                        window_index,
                        chunk_sha,
                        f"{heading}\n{window}",
                    )
                )
        if embedding_rows:
            vectors = asyncio.run(
                embedder.embed_passages([t for *_, t in embedding_rows])
            )
            with conn.cursor() as cur:
                for (source_url, chunk_id, window_index, chunk_sha, _), vector in zip(
                    embedding_rows, vectors, strict=True
                ):
                    cur.execute(
                        "SELECT public.store_rag_chunk_embeddings(%s::jsonb)",
                        (
                            Json(
                                [
                                    {
                                        "document_id": _document_id_for_source(conn, source_url),
                                        "chunk_id": chunk_id,
                                        "window_index": window_index,
                                        "embedding": vector,
                                        "embedding_model": embedder.model_name,
                                        "chunk_sha256": chunk_sha,
                                    }
                                ]
                            ),
                        ),
                    )
                conn.commit()
        ingested[doc_id] = doc["text"]
    return ingested


def search(
    conn: psycopg2.extensions.connection,
    query: str,
    limit: int,
    *,
    mode: str = "hybrid",
    keyword_weight: float = 0.2,
    query_embedding: Sequence[float] | None = None,
) -> list[dict[str, Any]]:
    """Run a retrieval RPC and return rows as dicts.

    Modes:
    - "keyword": pure keyword search via ``search_authorized_rag_chunks``.
    - "vector": hybrid via ``search_authorized_rag_chunks_hybrid`` with
      ``p_keyword_weight = 0`` (pure vector ranking).
    - "hybrid": hybrid with the given ``keyword_weight`` (default 0.2).
    """
    with conn.cursor() as cur:
        if mode == "keyword":
            cur.execute(
                "SELECT * FROM public.search_authorized_rag_chunks("
                " %s, %s, %s::text[], %s::uuid, %s::uuid[], %s::uuid, NULL)",
                (query, limit, [], EVAL_USER, [], EVAL_ORG),
            )
        elif mode == "vector":
            if query_embedding is None:
                raise HarnessError("vector search requires a query embedding")
            cur.execute(
                "SELECT * FROM public.search_authorized_rag_chunks_hybrid("
                " %s, %s::extensions.vector(384), %s, %s, %s::text[], %s::uuid, "
                "%s::uuid[], %s::uuid, NULL::uuid, 0::double precision)",
                (
                    query,
                    _vec_literal(query_embedding),
                    EMBEDDING_MODEL,
                    limit,
                    [],
                    EVAL_USER,
                    [],
                    EVAL_ORG,
                ),
            )
        elif mode == "hybrid":
            if query_embedding is None:
                raise HarnessError("hybrid search requires a query embedding")
            cur.execute(
                "SELECT * FROM public.search_authorized_rag_chunks_hybrid("
                " %s, %s::extensions.vector(384), %s, %s, %s::text[], %s::uuid, "
                "%s::uuid[], %s::uuid, NULL::uuid, %s::double precision)",
                (
                    query,
                    _vec_literal(query_embedding),
                    EMBEDDING_MODEL,
                    limit,
                    [],
                    EVAL_USER,
                    [],
                    EVAL_ORG,
                    keyword_weight,
                ),
            )
        else:
            raise HarnessError(f"unknown mode {mode!r}")
        columns = [d[0] for d in cur.description]
        rows = [dict(zip(columns, row, strict=False)) for row in cur.fetchall()]
    conn.commit()
    return rows


def _vec_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.8f}" for v in values) + "]"


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


_DOC_ALIASES: dict[str, str] = {}


def register_doc_aliases(mapping: dict[str, str]) -> None:
    global _DOC_ALIASES
    _DOC_ALIASES = mapping


def _row_is_relevant(question: Question, row: dict[str, Any]) -> bool:
    doc_id = str(row.get("document_id") or "")
    text = _norm(row.get("text") or "")
    for rel in question.relevant:
        if (_DOC_ALIASES.get(rel.doc) == doc_id or rel.doc == doc_id) and _norm(
            rel.substring
        ) in text:
            return True
    return False


def grade_hit(question: Question, rows: Sequence[dict[str, Any]]) -> bool:
    """True when any returned chunk matches a relevant doc+substring."""
    return any(_row_is_relevant(question, row) for row in rows)


def recall_at_k(question: Question, rows: Sequence[dict[str, Any]], k: int) -> float:
    if not question.relevant:
        return 0.0
    top = rows[:k]
    return 1.0 if grade_hit(question, top) else 0.0


def precision_at_k(
    question: Question, rows: Sequence[dict[str, Any]], k: int
) -> float:
    if k <= 0:
        return 0.0
    top = rows[:k]
    if not top:
        return 0.0
    hits = sum(1 for row in top if _row_is_relevant(question, row))
    return hits / k


def mrr(question: Question, rows: Sequence[dict[str, Any]]) -> float:
    for rank, row in enumerate(rows, start=1):
        if _row_is_relevant(question, row):
            return 1.0 / rank
    return 0.0


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def embed_query_sync(text: str) -> list[float]:
    from bintu.rag.embedding import FastEmbedEmbedder

    embedder = FastEmbedEmbedder()
    return asyncio.run(embedder.embed_query(text))


def _build_doc_aliases(
    conn: psycopg2.extensions.connection, docs: Sequence[dict[str, str]]
) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with conn.cursor() as cur:
        for doc in docs:
            cur.execute(
                "SELECT d.document_id FROM public.documents d "
                "WHERE d.canonical_url = %s",
                (f"https://eval.local/{doc['id']}.md",),
            )
            row = cur.fetchone()
            if row:
                mapping[doc["id"]] = str(row[0])
    return mapping


def _arm_labels() -> list[str]:
    """Ordered list of arm labels used in the result and report."""
    return ["keyword", "vector"] + [f"hybrid@kw={kw}" for kw in DEFAULT_KW_WEIGHTS[1:]]


def run(
    dsn: str,
    questions: Sequence[Question],
    ks: Sequence[int],
    *,
    quick: bool = False,
) -> dict[str, Any]:
    t0 = time.time()
    docs = load_corpus(CORPUS_DIR)
    conn = _connect(dsn)
    try:
        apply_migrations(dsn, apply_shim=COMPAT_SHIM.exists())
        ingested = ingest_documents(conn, docs)
        register_doc_aliases(_build_doc_aliases(conn, docs))
        query_embeddings = {q.id: embed_query_sync(q.question) for q in questions}

        per_question: list[dict[str, Any]] = []
        for q in questions:
            qresult: dict[str, Any] = {
                "id": q.id,
                "type": q.type,
                "question": q.question,
                "retrievals": {},
            }
            # keyword arm
            for k in ks:
                rows = search(conn, q.question, k, mode="keyword")
                qresult["retrievals"][f"keyword@k={k}"] = {
                    "top1_score": float(rows[0]["score"]) if rows else 0.0,
                    "hit": recall_at_k(q, rows, k) > 0,
                }
            # vector arm (kw=0) and hybrid sweep (kw in DEFAULT_KW_WEIGHTS)
            for kw in DEFAULT_KW_WEIGHTS:
                label = "vector" if kw == 0 else f"hybrid@kw={kw}"
                for k in ks:
                    rows = search(
                        conn,
                        q.question,
                        k,
                        mode="hybrid",
                        keyword_weight=kw,
                        query_embedding=query_embeddings[q.id],
                    )
                    qresult["retrievals"][f"{label}@k={k}"] = {
                        "top1_score": float(rows[0]["score"]) if rows else 0.0,
                        "hit": recall_at_k(q, rows, k) > 0,
                    }
            per_question.append(qresult)
    finally:
        conn.close()

    aggregate = _aggregate(per_question, ks)
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "duration_seconds": round(time.time() - t0, 3),
        "embedding_model": EMBEDDING_MODEL,
        "chunkers": dict(CHUNKER_COUNTS),
        "corpus_documents": len(docs),
        "questions": len(questions),
        "ks": list(ks),
        "kw_weights": list(DEFAULT_KW_WEIGHTS),
        "arms": _arm_labels(),
        "per_question": per_question,
        "aggregate": aggregate,
    }


def _aggregate(
    per_question: Sequence[dict[str, Any]], ks: Sequence[int]
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for mode in _arm_labels():
        out[mode] = {}
        for k in ks:
            key = f"{mode}@k={k}"
            recalls = [
                1.0 if q["retrievals"][key]["hit"] else 0.0 for q in per_question
            ]
            out[mode][str(k)] = {
                "recall_at_k": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
                "hits": sum(recalls),
                "n": len(recalls),
            }
    # Per-type breakdown for recall@5 for each arm.
    for qtype in sorted({q["type"] for q in per_question}):
        subset = [q for q in per_question if q["type"] == qtype]
        entry: dict[str, Any] = {"n": len(subset)}
        for mode in _arm_labels():
            if subset:
                value = round(
                    sum(
                        1.0 if q["retrievals"][f"{mode}@k=5"]["hit"] else 0.0
                        for q in subset
                    )
                    / len(subset),
                    4,
                )
            else:
                value = 0.0
            entry[f"{mode}_recall@5"] = value
        out[f"type:{qtype}"] = entry
    return out


def render_markdown(result: dict[str, Any]) -> str:
    ks = result["ks"]
    lines: list[str] = []
    lines.append("## Retrieval evaluation")
    lines.append("")
    lines.append(
        f"Corpus documents: {result['corpus_documents']} | "
        f"Questions: {result['questions']} | Model: {result['embedding_model']}"
    )
    lines.append("")
    # recall@k table per arm
    header = "| mode | " + " | ".join(f"recall@{k}" for k in ks) + " |"
    sep = "|---|---|" + "---|" * len(ks)
    lines.append(header)
    lines.append(sep)
    for mode in result["arms"]:
        cells = [f"{result['aggregate'][mode][str(k)]['recall_at_k']:.3f}" for k in ks]
        lines.append(f"| {mode} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("### Per question type (recall@5)")
    lines.append("")
    lines.append(
        "| type | n | " + " | ".join(result["arms"]) + " |"
    )
    lines.append("|---|---|---|---|" + "---|" * len(result["arms"]))
    for qtype, data in sorted(result["aggregate"].items()):
        if not qtype.startswith("type:"):
            continue
        row_cells = [f"{data[f'{m}_recall@5']:.3f}" for m in result["arms"]]
        lines.append(f"| {qtype[5:]} | {data['n']} | " + " | ".join(row_cells) + " |")
    lines.append("")
    lines.append("### No-answer top-1 scores (choose a threshold later)")
    lines.append("")
    lines.append("| id | vector top-1 | hybrid top-1 |")
    lines.append("|---|---|---|")
    for q in result["per_question"]:
        if q["type"] != "no-answer":
            continue
        v = q["retrievals"]["vector@k=1"]["top1_score"]
        h = q["retrievals"]["hybrid@kw=0.2@k=1"]["top1_score"]
        lines.append(f"| {q['id']} | {v:.4f} | {h:.4f} |")
    lines.append("")
    lines.append("### Questions where a non-keyword arm missed but keyword hit (per-k)")
    lines.append("")
    any_worse = False
    for q in result["per_question"]:
        for k in ks:
            v = q["retrievals"][f"keyword@k={k}"]["hit"]
            for mode in result["arms"][1:]:
                h = q["retrievals"][f"{mode}@k={k}"]["hit"]
                if v and not h:
                    any_worse = True
                    lines.append(f"- {q['id']} ({q['type']}) {mode}@k={k} missed, keyword hit")
    if not any_worse:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def write_results(result: dict[str, Any]) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS_DIR / f"{stamp}.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return path


def load_baseline(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def check_gate(
    result: dict[str, Any],
    baseline: dict[str, Any] | None,
    tolerance: float,
) -> tuple[bool, str]:
    if baseline is None:
        return False, (
            "baseline.json not found; cannot gate recall drop. "
            "Create one with: `python eval/run_eval.py --update-baseline` "
            "or retrieve the baseline from a previous run's artifact."
        )
    base_agg = baseline.get("aggregate", {})
    cur_agg = result.get("aggregate", {})
    arms = [a for a in base_agg if not a.startswith("type:")]
    checks = 0
    failures: list[str] = []
    worst = 0.0
    for arm in arms:
        for k, base_stats in base_agg[arm].items():
            base_recall = (base_stats or {}).get("recall_at_k")
            if base_recall is None:
                continue
            cur_recall = (cur_agg.get(arm, {}).get(k) or {}).get("recall_at_k")
            checks += 1
            if cur_recall is None:
                failures.append(f"{arm}@{k} missing in current run")
                continue
            drop = base_recall - cur_recall
            worst = max(worst, drop)
            if drop > tolerance:
                failures.append(f"{arm}@{k} {base_recall:.3f}->{cur_recall:.3f}")
    if checks == 0:
        return False, "baseline has no comparable recall entries"
    base_ch = baseline.get("chunkers")
    cur_ch = result.get("chunkers")
    if base_ch is not None and cur_ch is not None and set(base_ch) != set(cur_ch):
        failures.append(f"chunker mix changed {sorted(base_ch)}->{sorted(cur_ch)}")
    ok = not failures
    detail = (
        f"{checks} checks across {len(arms)} arms, worst drop={worst:.3f} "
        f"tolerance={tolerance:.3f} -> {'PASS' if ok else 'FAIL'}"
    )
    if failures:
        detail += " | " + "; ".join(failures)
    return ok, detail


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        default=os.getenv("BINTU_EVAL_DATABASE_URL"),
        help="DSN for a throwaway PostgreSQL+pgvector database",
    )
    parser.add_argument("--questions", type=Path, default=QUESTIONS_PATH)
    parser.add_argument("--ks", type=int, nargs="+", default=list(DEFAULT_KS))
    parser.add_argument("--baseline", type=Path, default=BASELINE_PATH)
    parser.add_argument(
        "--tolerance",
        type=float,
        default=float(os.getenv("BINTU_EVAL_TOLERANCE", DEFAULT_TOLERANCE)),
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="overwrite the baseline with the current run",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="run only the tiny 3-question subset used by the pytest smoke test",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if not args.database_url:
        print(
            "error: set BINTU_EVAL_DATABASE_URL to a throwaway local PostgreSQL+pgvector "
            "database (or pass --database-url). No remote/production database is used.",
            file=sys.stderr,
        )
        return 2

    questions = load_questions(args.questions)
    if args.quick:
        wanted = {"q01", "q10", "qa01"}
        questions = [q for q in questions if q.id in wanted]

    result = run(args.database_url, questions, args.ks, quick=args.quick)
    result_path = write_results(result)
    print(render_markdown(result))
    print(f"\nResults written to {result_path}")

    if args.update_baseline:
        args.baseline.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"Baseline updated at {args.baseline}")
        return 0

    baseline = load_baseline(args.baseline)
    ok, detail = check_gate(result, baseline, args.tolerance)
    print(f"Gate: {detail}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
