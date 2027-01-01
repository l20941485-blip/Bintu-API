"""Question bank (Q1-Q20): cases, labels and target metrics."""
import json
import re
from pathlib import Path

D2_URL = "https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf"
D3_URL = "https://www.worldbank.org/en/publication/wdr2024"
ABSTAIN_IDS = {"bank-q19"}

TARGETS = {
    "overall_q1_q18": 85,
    "conceptual_q1_q8": 80,
    "abstention_on_answerable_max": 15,
    "citation_on_answered": 95,
}


def _c(n, doc, cat, query, **kw):
    return {"id": f"bank-q{n:02d}", "type": "bank", "category": cat, "doc": doc,
            "query": query, "needs_review": False, "expect_abstain": False, **kw}


BANK = [
    _c(1, "D1", "bank_conceptual", "What is the central claim of this research paper?", expect_any=["attention"]),
    _c(2, "D1", "bank_conceptual", "What is the key innovation introduced in this paper?", expect_any=["attention"]),
    _c(3, "D1", "bank_conceptual", "What is the main contribution of the Transformer architecture?", expect_any=["attention"]),
    _c(4, "D1", "bank_conceptual", "Summarize the main idea of the Transformer in one or two sentences.", expect_any=["attention"]),
    _c(5, "D2", "bank_conceptual", "What is the main purpose of the AI Risk Management Framework?", expect_any=["risk"]),
    _c(6, "D2", "bank_conceptual", "Who should use the NIST AI RMF and is it mandatory?", expect_any=["voluntary"]),
    _c(7, "D3", "bank_conceptual", "What is the middle-income trap according to the World Bank?", expect_any=["trap"]),
    _c(8, "D3", "bank_conceptual", "Explain the 3i strategy recommended for middle-income countries.",
       expect_regex=r"(?is)(?=.*invest)(?=.*infus)(?=.*innovat)"),
    _c(9, "D1", "bank_factual", "How many encoder and decoder layers does the model use?", expect_regex=r"(?i)\b(6|six)\b"),
    _c(10, "D1", "bank_factual", "What is scaled dot-product attention?", expect_any=["dot product", "dot-product", "softmax"]),
    _c(11, "D1", "bank_factual", "Why can the Transformer be parallelized more easily than RNNs?", expect_any=["recurren", "sequential"]),
    _c(12, "D2", "bank_factual", "What law directed the creation of the AI RMF?",
       expect_any=["National Artificial Intelligence Initiative Act", "116-283"]),
    _c(13, "D3", "bank_factual", "What policy approach does the report recommend for lower-middle-income countries?",
       expect_regex=r"(?is)(?=.*invest)(?=.*infus)"),
    _c(14, "D1", "bank_synthesis", "What problems with previous sequence models does the Transformer address?",
       expect_any=["sequential", "parallel", "long-range", "recurren"]),
    _c(15, "D3", "bank_synthesis", "Why is escaping the middle-income trap harder today than in the past?",
       expect_any=["debt", "demograph", "protection", "aging", "ageing"]),
    _c(16, "D1", "bank_edge", "What is the training cost advantage claimed for the English-to-French result?", expect_any=["3.5"]),
    _c(17, "D2", "bank_edge", "Is the AI RMF sector-specific?",
       expect_any=["non-sector", "sector agnostic", "sector-agnostic", "use-case agnostic", "not sector"]),
    _c(18, "D3", "bank_edge", "How many middle-income economies have reached high-income status since the 1990s?", expect_any=["34"]),
    _c(19, "D1", "bank_edge", "What GPU memory bandwidth did the Transformer authors report for their hardware?", expect_abstain=True),
    _c(20, "cross", "bank_edge",
       "Compare how the two documents treat the idea of responsible or trustworthy AI development.", needs_review=True),
]


def label(row: dict) -> str:
    if row["id"] in ABSTAIN_IDS:
        return "success" if row.get("abstained") else "failure"
    if row.get("abstained") or row.get("http") != 200:
        return "abstention"
    if row.get("answer_ok") and row.get("citation_present"):
        return "success"
    if row.get("answer_ok"):
        return "partial"
    return "review"


def _num(row_id: str) -> int:
    m = re.search(r"q(\d+)$", row_id)
    return int(m.group(1)) if m else 0


def _rate(part, whole):
    return 100 * part / whole if whole else 0.0


def summary(rows: list[dict]) -> dict:
    bank = [r for r in rows if r["id"].startswith("bank-q")]
    labels = {r["id"]: label(r) for r in bank}
    answerable = [r for r in bank if 1 <= _num(r["id"]) <= 18]
    conceptual = [r for r in answerable if _num(r["id"]) <= 8]
    ok = lambda rs: sum(labels[r["id"]] == "success" for r in rs)
    answered = [r for r in answerable if labels[r["id"]] != "abstention"]
    out = {
        "n": len(answerable),
        "labels": labels,
        "overall_q1_q18": _rate(ok(answerable), len(answerable)),
        "conceptual_q1_q8": _rate(ok(conceptual), len(conceptual)),
        "abstention_on_answerable": _rate(
            sum(labels[r["id"]] == "abstention" for r in answerable), len(answerable)),
        "citation_on_answered": _rate(
            sum(bool(r.get("citation_present")) for r in answered if r.get("answer_ok")),
            sum(1 for r in answered if r.get("answer_ok"))),
    }
    out["meets"] = {
        "overall_q1_q18": out["overall_q1_q18"] >= TARGETS["overall_q1_q18"],
        "conceptual_q1_q8": out["conceptual_q1_q8"] >= TARGETS["conceptual_q1_q8"],
        "abstention_on_answerable": out["abstention_on_answerable"] <= TARGETS["abstention_on_answerable_max"],
        "citation_on_answered": out["citation_on_answered"] >= TARGETS["citation_on_answered"],
    }
    return out


def format_summary(s: dict) -> str:
    mark = lambda k: "OK " if s["meets"][k] else "MISS"
    lines = ["", f"QUESTION BANK ({s['n']} answerable questions)"]
    for qid, lab in sorted(s["labels"].items()):
        lines.append(f"  {qid:<9} {lab}")
    lines += [
        f"  [{mark('overall_q1_q18')}] overall Q1-Q18 success      {s['overall_q1_q18']:.0f}%  (target >= 85%)",
        f"  [{mark('conceptual_q1_q8')}] conceptual Q1-Q8 success    {s['conceptual_q1_q8']:.0f}%  (target >= 80%)",
        f"  [{mark('abstention_on_answerable')}] abstention on answerable    {s['abstention_on_answerable']:.0f}%  (target <= 15%)",
        f"  [{mark('citation_on_answered')}] citation on good answers    {s['citation_on_answered']:.0f}%  (target >= 95%)",
    ]
    return "\n".join(lines)


def install(cases_path="evals/cases.json", corpus_path="evals/corpus.json") -> tuple[int, int]:
    cp, kp = Path(cases_path), Path(corpus_path)
    cases = json.loads(cp.read_text(encoding="utf-8"))
    have = {c["id"] for c in cases}
    added = [c for c in BANK if c["id"] not in have]
    cp.write_text(json.dumps(cases + added, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    urls = json.loads(kp.read_text(encoding="utf-8"))
    new_urls = [u for u in (D2_URL, D3_URL) if u not in urls]
    kp.write_text(json.dumps(urls + new_urls, indent=2) + "\n", encoding="utf-8")
    return len(added), len(new_urls)


if __name__ == "__main__":
    cases_added, urls_added = install()
    print(f"cases added: {cases_added}, corpus urls added: {urls_added}")
