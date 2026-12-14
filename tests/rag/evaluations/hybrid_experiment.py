"""Report-only keyword vs hybrid comparison (needs the embed Edge Function)."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from bintu.rag.answer import RagAnswerService
from bintu.rag.embedding_edge import EdgeFunctionEmbedder
from bintu.rag.hybrid import (
    best_window_similarity,
    blend_rankings,
    split_into_windows,
)
from bintu.rag.retrieval import RagRetrievalService
from tests.rag.evaluations.rag_evaluation import CorpusRepository, _read_json
from tests.rag.evaluations.realistic_evaluation import TOP_K, classify

EVAL_DIR = Path(__file__).parent
CACHE = Path(tempfile.gettempdir()) / "bintu_embedding_cache.json"

SQL_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "did", "do",
        "does", "for", "from", "how", "i", "if", "in", "is", "it", "of", "on",
        "or", "so", "that", "the", "this", "to", "was", "what", "when",
        "where", "which", "who", "why", "will", "with", "you",
    }
)


def _key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def passage_texts(heading_path, text):
    heading = " > ".join(heading_path)
    return [f"{heading}\n{window}" for window in split_into_windows(text)]


class Vectors:
    def __init__(self, embedder: EdgeFunctionEmbedder) -> None:
        self._embedder = embedder
        self._cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}

    async def ensure(self, texts: list[str]) -> None:
        missing = list({_key(t): t for t in texts if _key(t) not in self._cache}.values())
        for start in range(0, len(missing), 30):
            part = missing[start : start + 30]
            vectors = await self._embedder.embed_passages(part)
            for text, vector in zip(part, vectors, strict=True):
                self._cache[_key(text)] = vector
            CACHE.write_text(json.dumps(self._cache))
            print(f"embedded {min(start + 30, len(missing))}/{len(missing)}", file=sys.stderr)

    def get(self, text: str) -> list[float]:
        return self._cache[_key(text)]


class HybridRepository(CorpusRepository):
    def __init__(self, corpus, vectors: Vectors, keyword_weight: float) -> None:
        super().__init__(corpus)
        self._vectors = vectors
        self._weight = keyword_weight
        import os

        raw_floor = os.environ.get("HYBRID_FLOOR", "").strip()
        self._floor = float(raw_floor) if raw_floor else None
        self._keep = float(os.environ.get("HYBRID_KEEP", "0.5"))

    async def search_chunks(
        self, *, query, limit, access_labels, owner_identity, document_id=None
    ):
        raw_terms = {t for t in re.split(r"\W+", query.lower().strip()) if t}
        terms = {t for t in raw_terms if t not in SQL_STOPWORDS} or raw_terms
        query_vector = self._vectors.get(query)
        requested = set(access_labels)
        authorized = []
        for document, chunk in self._chunks:
            if document_id and document["document_id"] != document_id:
                continue
            owner = document["owner_identity"]
            if owner is not None and owner != owner_identity:
                continue
            if requested and not requested.intersection(document["access_labels"]):
                continue
            authorized.append(chunk)
        matched = {}
        for chunk in authorized:
            searchable = (chunk.text + " " + " ".join(chunk.heading_path)).lower()
            matched[chunk.chunk_id] = {
                t for t in terms if re.search(rf"\b{re.escape(t)}\b", searchable)
            }
        count = len(authorized)
        weights = {
            t: math.log(1 + (count + 1) / (sum(t in m for m in matched.values()) + 1))
            for t in terms
        }
        total = max(sum(weights.values()), 1e-9)
        keyword = {}
        semantic = {}
        by_id = {}
        for chunk in authorized:
            fraction = sum(weights[t] for t in matched[chunk.chunk_id]) / total
            windows = [self._vectors.get(w) for w in passage_texts(chunk.heading_path, chunk.text)]
            similarity = best_window_similarity(query_vector, windows)
            by_id[chunk.chunk_id] = replace(chunk, score=fraction)
            keyword[chunk.chunk_id] = fraction
            if similarity is not None:
                semantic[chunk.chunk_id] = similarity
        ranked = blend_rankings(semantic, keyword, self._weight)
        if self._floor is not None:
            ranked = [
                (cid, score)
                for cid, score in ranked
                if semantic.get(cid, 0.0) >= self._floor
                or keyword.get(cid, 0.0) >= self._keep
            ]
        return [by_id[chunk_id] for chunk_id, _ in ranked[: max(limit, 1)]]


async def run(repository, questions):
    service = RagAnswerService(RagRetrievalService(repository))
    rows = []
    for q in questions:
        answer = await service.answer(
            query=q["question"].strip(),
            limit=TOP_K,
            access_labels=tuple(q["access_labels"]),
            owner_identity=q["owner_identity"],
            document_id=q.get("document_id"),
        )
        expected = {s["chunk_id"] for s in q["expected_evidence_spans"]}
        retrieved = {c.chunk_id for c in answer.retrieved_chunks}
        rows.append(
            {
                "id": q["id"],
                "outcome": classify(q, answer),
                "retrieved": bool(expected & retrieved) if expected else None,
            }
        )
    return rows


def summarize(rows):
    answerable = [r for r in rows if r["retrieved"] is not None]
    refusals = [r for r in rows if r["retrieved"] is None]
    n, m = len(answerable) or 1, len(refusals) or 1
    return {
        "retrieved": sum(r["retrieved"] for r in answerable) / n,
        "complete": sum(r["outcome"] == "complete" for r in answerable) / n,
        "wrong": sum(r["outcome"] == "wrong_answer" for r in answerable) / n,
        "abstain": sum(r["outcome"] == "correct_abstention" for r in refusals) / m,
    }


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", default="realistic_corpus_v2.json")
    parser.add_argument("--questions", default="realistic_questions_v2.json")
    parser.add_argument("--weights", default="0.2,0.5,1.0")
    parser.add_argument("--dump")
    args = parser.parse_args()
    corpus = _read_json(EVAL_DIR / args.corpus)
    questions = _read_json(EVAL_DIR / args.questions)["questions"]
    embedder = EdgeFunctionEmbedder(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        region=os.environ.get("EMBEDDING_FUNCTION_REGION"),
    )
    vectors = Vectors(embedder)
    texts = [q["question"].strip() for q in questions]
    for document in corpus["documents"]:
        for chunk in document["chunks"]:
            texts.extend(passage_texts(chunk["heading_path"], chunk["text"]))
    await vectors.ensure(texts)

    results = {"keyword": await run(CorpusRepository(corpus), questions)}
    for weight in (float(w) for w in args.weights.split(",")):
        repository = HybridRepository(corpus, vectors, weight)
        results[f"hybrid w={weight}"] = await run(repository, questions)

    if args.dump:
        Path(args.dump).write_text(json.dumps(results))
    print(f"{'mode':<16}{'retrieved':>10}{'complete':>10}{'wrong':>8}{'abstain':>9}")
    for name, rows in results.items():
        s = summarize(rows)
        print(
            f"{name:<16}{s['retrieved']:>10.3f}{s['complete']:>10.3f}"
            f"{s['wrong']:>8.3f}{s['abstain']:>9.3f}"
        )
    base = {r["id"]: r["outcome"] for r in results["keyword"]}
    for name, rows in list(results.items())[1:]:
        print(f"\n{name}: changes vs keyword")
        for row in rows:
            if row["outcome"] != base[row["id"]]:
                print(f"  {row['id']}: {base[row['id']]} -> {row['outcome']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
