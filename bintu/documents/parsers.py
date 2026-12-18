"""Parse uploaded documents into normalized Markdown with stable heading paths."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from bintu.documents.errors import DocumentRejected
from bintu.documents.limits import DEFAULT_LIMITS, UploadLimits
from bintu.documents.sniff import detect_format, safe_filename

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_BLANKS = re.compile(r"\n{3,}")
_MIN_PDF_TEXT_CHARS = 20


@dataclass(frozen=True)
class ParsedDocument:
    markdown: str
    title: str | None
    format: str
    sha256: str
    byte_count: int
    page_count: int | None = None
    sheet_count: int | None = None
    truncated: bool = False
    source_metadata: dict | None = None


@dataclass
class _Draft:
    markdown: str
    title: str | None = None
    page_count: int | None = None
    sheet_count: int | None = None
    truncated: bool = False
    source_metadata: dict | None = None


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL.sub("", text)
    return _BLANKS.sub("\n\n", text).strip()


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).replace("\r", " ").replace("\n", " ").replace("|", "\\|")
    return _CONTROL.sub("", text).strip()


def _markdown_table(rows: list[list[str]]) -> str:
    rows = [row for row in rows if any(row)]
    if not rows:
        return ""
    width = max(
        (max((i for i, v in enumerate(row) if v), default=-1) + 1 for row in rows),
        default=0,
    )
    if width == 0:
        return ""
    rows = [(row + [""] * width)[:width] for row in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join(["---"] * width) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows[1:]]
    return "\n".join(lines)


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentRejected(
            "invalid_document",
            "The text file is not valid UTF-8.",
            hint="Re-save the file with UTF-8 encoding and upload it again.",
        ) from exc


def _first_heading(markdown: str) -> str | None:
    match = re.search(r"^#\s+(.+)$", markdown, flags=re.MULTILINE)
    return match.group(1).strip() if match else None


def _parse_text(data: bytes, limits: UploadLimits) -> _Draft:
    markdown = _normalize(_decode(data))
    return _Draft(markdown=markdown, title=_first_heading(markdown))


def _parse_csv(data: bytes, limits: UploadLimits) -> _Draft:
    text = _decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows: list[list[str]] = []
    cells = 0
    truncated = False
    for index, row in enumerate(csv.reader(io.StringIO(text), dialect)):
        if index >= limits.max_rows_per_sheet:
            truncated = True
            break
        cells += len(row)
        if cells > limits.max_total_cells:
            truncated = True
            break
        rows.append([_cell(value) for value in row])
    return _Draft(markdown=_markdown_table(rows), truncated=truncated)


def _parse_pdf(data: bytes, limits: UploadLimits) -> _Draft:
    from pypdf import PdfReader

    from bintu.documents.metadata import from_pdf

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise DocumentRejected(
            "encrypted_document", "Encrypted PDFs are not supported."
        )
    total_pages = len(reader.pages)
    page_limit = min(total_pages, limits.max_pdf_pages)
    parts: list[str] = []
    for number in range(page_limit):
        text = _normalize(reader.pages[number].extract_text() or "")
        if text:
            parts.append(f"## Page {number + 1}\n\n{text}")
    body = "\n\n".join(parts)
    if len(re.sub(r"\s", "", body)) < _MIN_PDF_TEXT_CHARS:
        raise DocumentRejected(
            "no_text_layer",
            "The PDF has no extractable text.",
            hint="Scanned PDFs need OCR, which is not supported yet.",
        )
    title = None
    metadata = reader.metadata
    if metadata is not None and metadata.title:
        title = _normalize(str(metadata.title)) or None
    author = getattr(metadata, "author", None) if metadata is not None else None
    source_metadata = from_pdf(author, parts[0] if parts else None)
    return _Draft(
        markdown=body,
        title=title,
        page_count=total_pages,
        truncated=total_pages > page_limit,
        source_metadata=source_metadata or None,
    )


def _parse_docx(data: bytes, limits: UploadLimits) -> _Draft:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(io.BytesIO(data))
    blocks: list[str] = []
    title: str | None = None
    cells = 0
    truncated = False
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph = Paragraph(child, document)
            text = _normalize(paragraph.text)
            if not text:
                continue
            style = (paragraph.style.name if paragraph.style is not None else "") or ""
            level_match = re.match(r"Heading (\d)", style)
            if style == "Title":
                blocks.append(f"# {text}")
                title = title or text
            elif level_match:
                level = max(1, min(int(level_match.group(1)), 6))
                blocks.append(f"{'#' * level} {text}")
                if level == 1:
                    title = title or text
            elif style.startswith("List"):
                blocks.append(f"- {text}")
            else:
                blocks.append(text)
        elif tag == "tbl":
            table = Table(child, document)
            rows: list[list[str]] = []
            for row in table.rows:
                if len(rows) >= limits.max_rows_per_sheet or cells > limits.max_total_cells:
                    truncated = True
                    break
                values = [_cell(c.text) for c in row.cells]
                cells += len(values)
                rows.append(values)
            rendered = _markdown_table(rows)
            if rendered:
                blocks.append(rendered)
    if title is None:
        core_title = document.core_properties.title
        title = _normalize(core_title) if core_title else None
    return _Draft(
        markdown="\n\n".join(blocks), title=title or None, truncated=truncated
    )


def _parse_xlsx(data: bytes, limits: UploadLimits) -> _Draft:
    from openpyxl import load_workbook

    workbook = load_workbook(
        io.BytesIO(data), read_only=True, data_only=True, keep_links=False
    )
    try:
        truncated = len(workbook.worksheets) > limits.max_sheets
        parts: list[str] = []
        visible = 0
        cells = 0
        for sheet in workbook.worksheets[: limits.max_sheets]:
            if getattr(sheet, "sheet_state", "visible") != "visible":
                continue
            visible += 1
            rows: list[list[str]] = []
            for index, row in enumerate(sheet.iter_rows(values_only=True)):
                if index >= limits.max_rows_per_sheet:
                    truncated = True
                    break
                cells += len(row)
                if cells > limits.max_total_cells:
                    truncated = True
                    break
                rows.append([_cell(value) for value in row])
            table = _markdown_table(rows)
            if table:
                parts.append(f"## {_cell(sheet.title) or 'Sheet'}\n\n{table}")
            if cells > limits.max_total_cells:
                break
        return _Draft(
            markdown="\n\n".join(parts),
            sheet_count=visible,
            truncated=truncated,
        )
    finally:
        workbook.close()


_PARSERS: dict[str, Callable[[bytes, UploadLimits], _Draft]] = {
    "markdown": _parse_text,
    "text": _parse_text,
    "csv": _parse_csv,
    "pdf": _parse_pdf,
    "docx": _parse_docx,
    "xlsx": _parse_xlsx,
}


def parse_document(
    filename: str,
    data: bytes,
    limits: UploadLimits = DEFAULT_LIMITS,
) -> ParsedDocument:
    """Validate and parse an upload; raises DocumentRejected on any refusal."""
    fmt = detect_format(filename, data, limits)
    try:
        draft = _PARSERS[fmt](data, limits)
    except DocumentRejected:
        raise
    except Exception as exc:  # parser libraries raise many unrelated types
        raise DocumentRejected(
            "invalid_document", "The document could not be read."
        ) from exc

    markdown = _normalize(draft.markdown)
    truncated = draft.truncated
    if len(markdown) > limits.max_text_chars:
        markdown = markdown[: limits.max_text_chars]
        truncated = True
    if not markdown:
        raise DocumentRejected(
            "no_ingestable_content", "The document contains no readable text."
        )
    title = draft.title or PurePosixPath(safe_filename(filename)).stem or None
    return ParsedDocument(
        markdown=markdown,
        title=title,
        format=fmt,
        sha256=hashlib.sha256(data).hexdigest(),
        byte_count=len(data),
        page_count=draft.page_count,
        sheet_count=draft.sheet_count,
        truncated=truncated,
        source_metadata=draft.source_metadata,
    )
