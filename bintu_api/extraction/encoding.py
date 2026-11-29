import codecs
import re

_LEGACY_SINGLE_BYTE = frozenset(
    {
        "cp1252",
        "windows-1252",
        "latin-1",
        "latin1",
        "iso-8859-1",
        "iso8859-1",
    }
)

_META_CHARSET_RE = re.compile(
    r"""<meta[^>]+(?:charset\s*=|http-equiv=["']?content-type["']?[^>]*content=["']?[^"']*charset=)\s*["']?([a-zA-Z0-9._-]+)""",
    re.IGNORECASE,
)


def _valid_codec(name: str | None) -> str | None:
    if not name:
        return None
    cleaned = name.strip().strip("\"'").lower()
    if not cleaned:
        return None
    try:
        codecs.lookup(cleaned)
        return cleaned
    except LookupError:
        return None


def resolve_html_encoding(html_bytes: bytes, declared_charset: str | None) -> str:
    """Resolve a safe character encoding for HTML bytes prior to parsing or decoding."""
    if not html_bytes:
        return _valid_codec(declared_charset) or "utf-8"

    if html_bytes.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"

    header_enc = _valid_codec(declared_charset)
    head_sample = html_bytes[:8192].decode("latin-1", errors="ignore")
    meta_match = _META_CHARSET_RE.search(head_sample)
    meta_enc = _valid_codec(meta_match.group(1)) if meta_match else None

    utf8_text: str | None = None
    try:
        utf8_text = html_bytes.decode("utf-8")
    except UnicodeDecodeError:
        utf8_text = None

    if utf8_text is not None:
        if meta_enc in {"utf-8", "utf8"}:
            return "utf-8"
        if (header_enc is None or header_enc in _LEGACY_SINGLE_BYTE) and any(ord(ch) > 127 for ch in utf8_text):
            return "utf-8"

    return header_enc or meta_enc or "utf-8"
