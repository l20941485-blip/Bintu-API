"""Host and IDN normalization helpers, including emoji and symbol labels."""

from __future__ import annotations

import re
import unicodedata

import idna

_ASCII_LABEL_RE = re.compile(r"^[a-z0-9-]+$")


_FORBIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Zs", "Zl", "Zp"})


def validate_symbol_ace_label(label: str) -> None:
    """Accept only canonical Punycode that decodes to safe non-ASCII text."""
    body = label[4:].lower()
    if len(body) < 2 or body.endswith("-"):
        raise idna.IDNAError("Malformed Punycode label")
    try:
        decoded = body.encode("ascii").decode("punycode")
        reencoded = decoded.encode("punycode").decode("ascii")
    except (UnicodeError, ValueError) as error:
        raise idna.IDNAError("Malformed Punycode label") from error
    if decoded.isascii() or reencoded != body:
        raise idna.IDNAError("Non-canonical Punycode label")
    if unicodedata.normalize("NFC", decoded) != decoded:
        raise idna.IDNAError("Punycode label is not NFC")
    if any(unicodedata.category(ch) in _FORBIDDEN_CATEGORIES for ch in decoded):
        raise idna.IDNAError("Punycode label contains forbidden characters")


def normalize_idn_host(host: str) -> str:
    """Normalize a domain host to ASCII Punycode, supporting emoji and symbol labels."""
    normalized = host.strip().rstrip(".").lower()
    if not normalized:
        raise idna.IDNAError("Empty hostname")

    try:
        return idna.encode(normalized, uts46=True).decode("ascii")
    except idna.IDNAError:
        encoded_labels: list[str] = []
        for raw_label in normalized.split("."):
            if not raw_label:
                raise idna.IDNAError("Empty domain label") from None

            if raw_label.isascii():
                if len(raw_label) > 63 or not _ASCII_LABEL_RE.match(raw_label):
                    raise idna.IDNAError(f"Invalid ASCII label: {raw_label!r}") from None
                if raw_label.startswith("-") or raw_label.endswith("-"):
                    raise idna.IDNAError(f"Invalid hyphen placement in label: {raw_label!r}") from None
                if raw_label.startswith("xn--"):
                    validate_symbol_ace_label(raw_label)
                encoded_labels.append(raw_label)
            else:
                folded = unicodedata.normalize("NFC", raw_label.casefold())
                if any(unicodedata.category(ch) in _FORBIDDEN_CATEGORIES for ch in folded):
                    raise idna.IDNAError("Label contains forbidden characters") from None
                puny = folded.encode("punycode").decode("ascii")
                ace_label = f"xn--{puny}"
                if len(ace_label) > 63:
                    raise idna.IDNAError("Encoded label exceeds 63 octets") from None
                encoded_labels.append(ace_label)

        candidate = ".".join(encoded_labels)
        if len(candidate) > 253:
            raise idna.IDNAError("Hostname exceeds 253 characters") from None
        return candidate
