import itertools
import re
import unicodedata


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    return re.sub(r"\s+", " ", text).strip().casefold()


def verify_span(source: str, start, end, quote: str) -> bool:
    if start is None or end is None:
        return False
    if not (0 <= start < end <= len(source)):
        return False
    return normalize(source[start:end]) == normalize(quote)


def span_present(citation: dict) -> bool:
    return citation.get("char_start") is not None and citation.get("char_end") is not None


def chunks_contiguous(chunks: list[dict]) -> list[str]:
    errors = []
    ordered = sorted(chunks, key=lambda c: c["char_start"])
    for prev, cur in itertools.pairwise(ordered):
        if cur["char_start"] < prev["char_end"]:
            errors.append(f"overlap {prev.get('chunk_id')} / {cur.get('chunk_id')}")
    return errors


def answer_has_expected(answer: str, expected_any: list[str]) -> bool:
    a = normalize(answer)
    return any(normalize(e) in a for e in expected_any)


def abstained(response: dict) -> bool:
    return response.get("status") == "insufficient_evidence" or bool(response.get("abstained"))
