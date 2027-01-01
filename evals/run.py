import argparse
import getpass
import http.client
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from evals.checks import answer_has_expected, normalize, span_present

BASE = os.environ.get("BINTU_BASE_URL", "https://bintu-api.onrender.com")
ROUTE = os.environ.get("BINTU_ROUTE", "/api/v1/rag/answers")
SCOPE = {
    k: os.environ[v]
    for k, v in (("organization_id", "BINTU_ORG_ID"), ("collection_id", "BINTU_COLLECTION_ID"))
    if os.environ.get(v)
}

RESULTS_DIR = Path("evals/results")


DOC_ANCHORS = {
    "D1": [
        "We propose a new simple network architecture, the Transformer, based solely on attention mechanisms",
        "Transformer encoder decoder stack of identical layers",
        "scaled dot-product attention",
    ],
    "D2": [
        "The Framework is intended to be voluntary, rights-preserving, non-sector-specific, and use-case agnostic",
        "AI RMF Core Govern Map Measure Manage",
    ],
    "D3": [
        "Since the 1990s, only 34 middle-income economies have succeeded",
        "middle-income trap",
    ],
}


def ask(key: str, query: str, document_id: str | None = None) -> tuple[int, dict, float]:
    payload = {"query": query, **SCOPE}
    if document_id:
        payload["document_id"] = document_id
    req = urllib.request.Request(
        BASE + ROUTE,
        data=json.dumps(payload).encode(),
        headers={"X-API-Key": key, "Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.status, json.load(r), time.time() - t0
        except urllib.error.HTTPError as e:
            raw = e.read() or b""
            try:
                body = json.loads(raw)
            except ValueError:
                body = {"detail": raw.decode("utf-8", "replace")[:300] or "<empty body>"}
            return e.code, body, time.time() - t0
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError):
            time.sleep(3 * (attempt + 1))
    return 0, {"detail": "network error after 3 attempts"}, time.time() - t0


def citation_covers_answer(row: dict, case: dict) -> bool | None:
    must = case.get("must_include")
    if not must:
        return None
    cites = row.get("_citations") or []
    answer_norm = normalize(row.get("answer", ""))
    for m in must:
        m_norm = normalize(m)
        if m_norm and m_norm not in answer_norm:
            return False
        for c in cites:
            quote = normalize(c.get("quote", "") or "")
            if m_norm and m_norm in quote:
                return True
    return False


def grade(case: dict, status: int, body: dict) -> dict:
    answer = body.get("answer") or ""
    if not isinstance(answer, str):
        answer = json.dumps(answer)
    cites = body.get("citations") or []
    abstained = bool(body.get("insufficient_evidence"))
    r = {"id": case["id"], "type": case["type"], "category": case.get("category"),
         "http": status, "abstained": abstained}
    if case.get("expect_abstain"):
        r["answer_ok"] = abstained
    elif abstained or status != 200:
        r["answer_ok"] = False
    elif case.get("expect_any"):
        r["answer_ok"] = answer_has_expected(answer, case["expect_any"])
    elif case.get("expect_regex"):
        r["answer_ok"] = bool(re.search(case["expect_regex"], answer))
    else:
        r["answer_ok"] = True
    if not case.get("expect_abstain"):
        r["citation_present"] = bool(cites)
        r["span_non_null"] = bool(cites) and all(span_present(c) for c in cites)
        r["verified"] = bool(cites) and all(c.get("verification_status") in ("verified", "ok") for c in cites)
        r["_citations"] = cites
        r["answer"] = answer[:300]
        r["citation_covers_answer"] = citation_covers_answer(r, case)
    r["answer"] = answer[:300]
    return r


def pct(rows, key):
    vals = [r[key] for r in rows if key in r and isinstance(r[key], bool)]
    return f"{100 * sum(vals) / len(vals):.0f}% ({sum(vals)}/{len(vals)})" if vals else "n/a"


def percentile(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    k = (len(s) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(s) - 1)
    if f == c:
        return s[f]
    return s[f] + (s[c] - s[f]) * (k - f)


def latency_stats(rows):
    vals = [r["seconds"] for r in rows if "seconds" in r and isinstance(r["seconds"], (int, float))]
    if not vals:
        return {"p50": None, "p90": None, "mean": None, "count": 0}
    return {
        "p50": round(percentile(vals, 50), 3),
        "p90": round(percentile(vals, 90), 3),
        "mean": round(statistics.mean(vals), 3),
        "count": len(vals),
    }


def category_report(cases, rows):
    by_cat = {}
    for c in cases:
        cat = c.get("category") or "uncategorized"
        by_cat.setdefault(cat, {"cases": [], "rows": []})
    for r in rows:
        cat = r.get("category") or "uncategorized"
        if cat in by_cat:
            by_cat[cat]["rows"].append(r)
    out = {}
    for cat, data in sorted(by_cat.items()):
        rows_cat = data["rows"]
        cov = [r["citation_covers_answer"] for r in rows_cat if r.get("citation_covers_answer") is not None]
        out[cat] = {
            "n": len(rows_cat),
            "answer_ok": pct(rows_cat, "answer_ok"),
            "answer_ok_count": sum(1 for r in rows_cat if r.get("answer_ok")),
            "citation_present": pct(rows_cat, "citation_present"),
            "span_non_null": pct(rows_cat, "span_non_null"),
            "verified": pct(rows_cat, "verified"),
            "citation_covers_answer": (f"{100 * sum(cov) / len(cov):.0f}% ({sum(cov)}/{len(cov)})" if cov else "n/a"),
            "latency": latency_stats(rows_cat),
        }
    return out


def all_answer_cases_abstained(cases: list[dict], rows: list[dict]) -> bool:
    """True when every case that expects an answer came back abstained."""
    answer_case_ids = {c["id"] for c in cases if not c.get("expect_abstain") and not c.get("needs_review")}
    if not answer_case_ids:
        return False
    by_id = {r["id"]: r for r in rows}
    return all(by_id.get(cid, {}).get("abstained") is True for cid in answer_case_ids)


def save_results(cases, rows, skipped):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    payload = {
        "timestamp": stamp,
        "skipped": skipped,
        "cases": cases,
        "rows": rows,
        "category_report": category_report(cases, rows),
        "overall": {
            "answer_ok": pct(rows, "answer_ok"),
            "citation_present": pct(rows, "citation_present"),
            "span_non_null": pct(rows, "span_non_null"),
            "verified": pct(rows, "verified"),
            "latency": latency_stats(rows),
        },
    }
    path = RESULTS_DIR / f"{stamp}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_result(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compare(a_path: str, b_path: str) -> str:
    a = load_result(a_path)
    b = load_result(b_path)
    ca = a["category_report"]
    cb = b["category_report"]
    cats = sorted(set(ca) | set(cb))
    lines = [f"compare {a_path} -> {b_path}", ""]
    header = f"{'category':<22} {'answer_ok Δ':>12} {'p50 Δ':>9} {'p90 Δ':>9}"
    lines.append(header)
    lines.append("-" * len(header))
    for cat in cats:
        ra, rb = ca.get(cat, {}), cb.get(cat, {})
        def pct_num(d):
            n = d.get("n", 0)
            c = d.get("answer_ok_count", 0)
            return round(100 * c / n, 2) if n else None
        da, db = pct_num(ra), pct_num(rb)
        ans_d = f"{db - da:+.2f}pt" if da is not None and db is not None else "n/a"
        la, lb = ra.get("latency", {}), rb.get("latency", {})
        p50_d = f"{(lb.get('p50') or 0) - (la.get('p50') or 0):+.3f}s" if la.get("p50") is not None and lb.get("p50") is not None else "n/a"
        p90_d = f"{(lb.get('p90') or 0) - (la.get('p90') or 0):+.3f}s" if la.get("p90") is not None and lb.get("p90") is not None else "n/a"
        lines.append(f"{cat:<22} {ans_d:>12} {p50_d:>9} {p90_d:>9}")
    lines.append("")
    lines.append(f"a={a_path} (ts={a.get('timestamp')})  b={b_path} (ts={b.get('timestamp')})")
    return "\n".join(lines)


def resolve_doc_ids(key: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for doc, anchors in DOC_ANCHORS.items():
        for anchor in anchors:
            _, body, _ = ask(key, anchor)
            cites = body.get("citations") or []
            if cites:
                out[doc] = cites[0]["document_id"]
                break
    missing = [d for d in DOC_ANCHORS if d not in out]
    if missing:
        raise SystemExit(f"could not resolve documents {missing}; rerun or use --unscoped")
    print("scoped documents:", {k: v[:8] for k, v in out.items()})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Bintu eval suite")
    parser.add_argument("--compare", nargs=2, metavar=("A", "B"), help="compare two result files")
    parser.add_argument("--unscoped", action="store_true", help="do not send document_id")
    parser.add_argument("--only", help="comma-separated case ids to run")
    args = parser.parse_args()

    if args.compare:
        print(compare(args.compare[0], args.compare[1]))
        return 0

    key = os.environ.get("BINTU_API_KEY") or "".join(getpass.getpass("API key: ").split())
    cases = json.loads(Path("evals/cases.json").read_text(encoding="utf-8"))
    doc_ids = {} if args.unscoped else resolve_doc_ids(key)
    rows = []
    skipped = 0
    only = set(args.only.split(",")) if args.only else None
    for c in cases:
        if only and c["id"] not in only:
            continue
        if c.get("needs_review"):
            skipped += 1
            print(f"SKIP {c['id']} (needs_review)")
            continue
        status, body, secs = ask(key, c["query"], doc_ids.get(c.get("doc")))
        row = grade(c, status, body)
        row["seconds"] = round(secs, 1)
        rows.append(row)
        print(("PASS " if row["answer_ok"] else "FAIL ") + c["id"], f"{row['seconds']}s")
        if not row["answer_ok"]:
            print("   abstained =", row["abstained"], "| answer =", row["answer"][:160].replace("\n", " "))
            if status != 200:
                print("   HTTP", status, body.get("detail"))
    if skipped:
        print(f"\n{skipped} case(s) skipped (needs_review)")
    path = save_results(cases, rows, skipped)
    print(f"results saved to {path}")
    if all_answer_cases_abstained(cases, rows):
        print("No documents found for this key. Ingest the corpus first.")
        return 1
    print("\nanswer_ok       ", pct(rows, "answer_ok"))
    for cat, rep in sorted(category_report(cases, rows).items()):
        print(f"  {cat:<22} answer_ok={rep['answer_ok']} citation={rep['citation_present']} span={rep['span_non_null']} verified={rep['verified']} covers={rep['citation_covers_answer']} p50={rep['latency']['p50']} p90={rep['latency']['p90']}")
    if any(r['id'].startswith('bank-q') for r in rows):
        from evals.bank import format_summary, summary
        print(format_summary(summary(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
