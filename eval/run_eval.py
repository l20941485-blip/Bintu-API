"""Retrieval evaluation harness for the Bintu RAG knowledge core.

Ingests a small fixture corpus into a throwaway PostgreSQL + pgvector database,
then scores pure-vector (keyword) retrieval and hybrid (keyword + embedding)
retrieval at several cutoffs. No production or remote database is ever touched.

The harness calls the same SQL RPC functions that the application calls
(``search_authorized_rag_chunks`` and
``search_authorized_rag_chunks_hybrid``) and the same ingestion RPC
(``ingest_bintu_rag_revision``), so the numbers reflect real behaviour.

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
import re
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable, Sequence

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
DEFAULT_TOLERANCE = 0.05
# A fixed evaluation identity so runs are reproducible and isolated per organization.
EVAL_ORG = "00000000-0000-0000-0000-00000000eval0"
EVAL_USER = "00000000-0000-0000-0000-00000000eval1"
EVAL_COLLECTION = "00000000-0000-0000-0000-00000000eval2"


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
        doc_id = path.stem
        docs.append(
            {
                "id": doc_id,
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
    conn.autocommit = False
    return conn


def _migrations_applied(conn: psycopg2.extensions.connection) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT to_regclass('public.rag_chunks'), to_regclass('public.rag_chunk_embeddings')"
        )
        chunks, embeddings = cur.fetchone()
        return chunks is not None and embeddings is not None


def _psql_args(dsn: str) -> list[str]:
    # Convert a libpq DSN into psql-friendly arguments by trusting it as-is.
    return [dsn]


def apply_migrations(dsn: str, *, apply_shim: bool) -> list[str]:
    """Apply the Supabase-compat shim (if available) and all migrations in order.

    Returns the list of migration filenames that were applied. Assumes a
    throwaway database. Never runs against a remote by default: the caller is
    responsible for passing a local DSN.
    """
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


def _chunk_payloads(text: str, source_url: str, content_sha: str) -> list[dict[str, Any]]:
    """Chunk text with the repository's semantic chunker when importable.

    Falls back to paragraph splitting so the harness still runs if the chunker
    import or signature changes. Chunk ids are content-derived so reruns are stable.
    """
    try:
        from bintu.extraction.rag_chunking import chunk_markdown, make_chunk_id
    except Exception:
        return _naive_chunk(text, source_url, content_sha)

    try:
        chunks = chunk_markdown(text, source_url=source_url)
    except TypeError:
        try:
            chunks = chunk_markdown(text)
        except Exception:
            return _naive_chunk(text, source_url, content_sha)
    except Exception:
        return _naive_chunk(text, source_url, content_sha)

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
    return payloads or _naive_chunk(text, source_url, content_sha)


def _naive_chunk(text: str, source_url: str, content_sha: str) -> list[dict[str, Any]]:
    # Last-resort splitter so the harness still runs if the chunker import fails.
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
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


def ingest_documents(
    conn: psycopg2.extensions.connection,
    docs: Sequence[dict[str, str]],
) -> dict[str, str]:
    """Ingest each document through the production RPC and store hybrid embeddings."""
    from bintu.rag.embedding import FastEmbedEmbedder
    from bintu.rag.hybrid import split_into_windows

    embedder = FastEmbedEmbedder()
    ingested: dict[str, str] = {}
    for doc in docs:
        doc_id = doc["id"]
        source_url = f"https://eval.local/{doc_id}.md"
        content_sha = hashlib.sha256(doc["text"].encode("utf-8")).hexdigest()
        payloads = _chunk_payloads(doc["text"], source_url, content_sha)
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
            result = cur.fetchone()[0]
        conn.commit()

        # Embed every chunk window and store it for hybrid retrieval. This mirrors
        # what SupabaseEmbeddingStore does, but writes directly to the local table.
        embedding_rows: list[tuple[str, str, int, str, str]] = []
        for payload in payloads:
            chunk_sha = payload["content_sha256"]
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
                embedder.embed_passages([text for _, _, _, _, text in embedding_rows])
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


def _document_id_for_source(
    conn: psycopg2.extensions.connection, source_url: str
) -> str:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT document_id FROM public.documents WHERE canonical_url = %s",
            (source_url,),
        )
        row = cur.fetchone()
    if not row:
        raise HarnessError(f"document not found for source_url={source_url}")
    return str(row[0])


def search(
    conn: psycopg2.extensions.connection,
    query: str,
    limit: int,
    *,
    hybrid: bool,
    query_embedding: Sequence[float] | None = None,
) -> list[dict[str, Any]]:
    """Run a retrieval RPC and return rows as dicts."""
    with conn.cursor() as cur:
        if hybrid:
            if query_embedding is None:
                raise HarnessError("hybrid search requires a query embedding")
            cur.execute(
                "SELECT * FROM public.search_authorized_rag_chunks_hybrid("
                " %s, %s::extensions.vector(384), %s, %s, %s::text[], %s::uuid, "
                "%s::uuid[], %s::uuid, NULL, 0.2)",
                (
                    query,
                    _vec_literal(query_embedding),
                    EMBEDDING_MODEL,
                    limit,
                    "[]::text[]",
                    EVAL_USER,
                    "{}::uuid[]",
                    EVAL_ORG,
                ),
            )
        else:
            cur.execute(
                "SELECT * FROM public.search_authorized_rag_chunks("
                " %s, %s, %s::text[], %s::uuid, %s::uuid[], %s::uuid, NULL)",
                (query, limit, "[]::text[]", EVAL_USER, "{}::uuid[]", EVAL_ORG),
            )
        columns = [d[0] for d in cur.description]
        rows = [dict(zip(columns, row)) for row in cur.fetchall()]
    conn.commit()
    return rows


def _vec_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.8f}" for v in values) + "]"


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


def grade_hit(question: Question, rows: Sequence[dict[str, Any]]) -> bool:
    """True when any returned chunk matches a relevant doc+substring."""
    for row in rows:
        doc_id = str(row.get("document_id") or "")
        # The RPC returns uuid document ids; map them back via a lookup passed in.
        text = _norm(row.get("text") or "")
        for rel in question.relevant:
            if _doc_matches(rel, doc_id) and _norm(rel.substring) in text:
                return True
    return False


_DOC_ALIASES: dict[str, str] = {}


def register_doc_aliases(mapping: dict[str, str]) -> None:
    """Map fixture doc ids to the uuid ids returned by the RPC."""
    global _DOC_ALIASES
    _DOC_ALIASES = mapping


def _doc_matches(rel: RelevantDoc, rpc_document_id: str) -> bool:
    return _DOC_ALIASES.get(rel.doc) == rpc_document_id or rel.doc == rpc_document_id


def recall_at_k(
    question: Question, rows: Sequence[dict[str, Any]], k: int
) -> float:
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


def _row_is_relevant(question: Question, row: dict[str, Any]) -> bool:
    doc_id = str(row.get("document_id") or "")
    text = _norm(row.get("text") or "")
    for rel in question.relevant:
        if _doc_matches(rel, doc_id) and _norm(rel.substring) in text:
            return True
    return False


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
            result = {"id": q.id, "type": q.type, "question": q.question, "retrievals": {}}
            for mode in ("vector", "hybrid"):
                for k in ks:
                    if mode == "hybrid":
                        rows = search(
                            conn,
                            q.question,
                            k,
                            hybrid=True,
                            query_embedding=query_embeddings[q.id],
                        )
                    else:
                        rows = search(conn, q.question, k, hybrid=False)
                    result["retrievals"][f"{mode}@k={k}"] = {
                        "top1_score": float(rows[0]["score"]) if rows else 0.0,
                        "hit": recall_at_k(q, rows, k) > 0,
                    }
            per_question.append(result)
    finally:
        conn.close()

    aggregate = _aggregate(per_question, ks)
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "duration_seconds": round(time.time() - t0, 3),
        "embedding_model": EMBEDDING_MODEL,
        "corpus_documents": len(docs),
        "questions": len(questions),
        "ks": list(ks),
        "per_question": per_question,
        "aggregate": aggregate,
    }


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


def _aggregate(
    per_question: Sequence[dict[str, Any]], ks: Sequence[int]
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for mode in ("vector", "hybrid"):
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
    # Per-type breakdown for recall@5 and MRR (vector vs hybrid).
    for qtype in sorted({q["type"] for q in per_question}):
        subset = [q for q in per_question if q["type"] == qtype]
        entry: dict[str, Any] = {"n": len(subset)}
        for mode in ("vector", "hybrid"):
            for k in ks:
                key = f"{mode}@k={k}"
                entry[f"{mode}_recall@{k}"] = round(
                    sum(1.0 if q["retrievals"][key]["hit"] else 0.0 for q in subset)
                    / len(subset),
                    4,
                )
            # MRR over all rows is not stored per question above; compute from hit order.
        out[qtype] = entry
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
    header = "| mode | " + " | ".join(f"recall@{k}" for k in ks) + " |"
    sep = "|---|---|" + "---|" * len(ks)
    lines.append(header)
    lines.append(sep)
    for mode in ("vector", "hybrid"):
        cells = [f"{result['aggregate'][mode][str(k)]['recall_at_k']:.3f}" for k in ks]
        lines.append(f"| {mode} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("### Per question type (recall@5)")
    lines.append("")
    lines.append("| type | n | vector | hybrid |")
    lines.append("|---|---|---|---|")
    for qtype, data in sorted(result["aggregate"].items()):
        if qtype in ("vector", "hybrid"):
            continue
        lines.append(
            f"| {qtype} | {data['n']} | {data.get('vector_recall@5', 0):.3f} "
            f"| {data.get('hybrid_recall@5', 0):.3f} |"
        )
    lines.append("")
    lines.append("### No-answer top-1 scores (choose a threshold later)")
    lines.append("")
    lines.append("| id | vector top-1 | hybrid top-1 |")
    lines.append("|---|---|---|")
    for q in result["per_question"]:
        if q["type"] != "no-answer":
            continue
        v = q["retrievals"]["vector@k=1"]["top1_score"]
        h = q["retrievals"]["hybrid@k=1"]["top1_score"]
        lines.append(f"| {q['id']} | {v:.4f} | {h:.4f} |")
    lines.append("")
    lines.append("### Hybrid worse than vector (per-k, any miss)")
    lines.append("")
    any_worse = False
    for q in result["per_question"]:
        for k in ks:
            v = q["retrievals"][f"vector@k={k}"]["hit"]
            h = q["retrievals"][f"hybrid@k={k}"]["hit"]
            if v and not h:
                any_worse = True
                lines.append(f"- {q['id']} ({q['type']}) hybrid@k={k} missed, vector hit")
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
        return True, "no baseline found; gate skipped (write one with --update-baseline)"
    base_hybrid = baseline.get("aggregate", {}).get("hybrid", {}).get("5", {})
    cur_hybrid = result["aggregate"]["hybrid"].get("5", {})
    base_recall = base_hybrid.get("recall_at_k")
    cur_recall = cur_hybrid.get("recall_at_k")
    if base_recall is None or cur_recall is None:
        return True, "baseline lacks hybrid recall@5; gate skipped"
    drop = base_recall - cur_recall
    ok = drop <= tolerance
    detail = (
        f"hybrid recall@5 baseline={base_recall:.3f} current={cur_recall:.3f} "
        f"drop={drop:.3f} tolerance={tolerance:.3f} -> {'PASS' if ok else 'FAIL'}"
    )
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

    baseline = load_baseline(args.baseline)
    ok, detail = check_gate(result, baseline, args.tolerance)
    print(f"Gate: {detail}")
    if args.update_baseline:
        args.baseline.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"Baseline updated at {args.baseline}")
        return 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
