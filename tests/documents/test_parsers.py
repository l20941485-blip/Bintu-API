"""Uploaded documents become safe, normalized Markdown or are rejected."""

from __future__ import annotations

import hashlib
import io
import zipfile

import pytest
from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter

from bintu.documents import DocumentRejected, UploadLimits, parse_document


def make_pdf(pages: list[str]) -> bytes:
    count = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(count))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {count} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Contents {5 + 2 * i} 0 R "
                f"/Resources << /Font << /F1 3 0 R >> >> >>"
            ).encode()
        )
        objects.append(
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
        )
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def make_docx() -> bytes:
    document = Document()
    document.add_heading("Policy Handbook", level=1)
    document.add_paragraph("Introductory text.")
    document.add_heading("Leave", level=2)
    document.add_paragraph("Staff receive 25 days.", style="List Bullet")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Role", "Days"
    table.cell(1, 0).text, table.cell(1, 1).text = "Staff", "25"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_xlsx(extra_rows: int = 0) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Budget"
    sheet.append(["Item", "Cost"])
    sheet.append(["Pens", 12])
    for i in range(extra_rows):
        sheet.append([f"Row{i}", i])
    hidden = workbook.create_sheet("Hidden")
    hidden.append(["secret-value"])
    hidden.sheet_state = "hidden"
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def rejected(filename: str, data: bytes, **limits) -> DocumentRejected:
    with pytest.raises(DocumentRejected) as exc:
        parse_document(filename, data, UploadLimits(**limits))
    return exc.value


def test_markdown_keeps_headings_and_title() -> None:
    parsed = parse_document("notes.md", b"# Guide\n\nBody text.\n")
    assert parsed.format == "markdown" and parsed.title == "Guide"
    assert "# Guide" in parsed.markdown
    assert parsed.sha256 == hashlib.sha256(b"# Guide\n\nBody text.\n").hexdigest()
    assert parsed.byte_count == len(b"# Guide\n\nBody text.\n")


def test_text_without_heading_uses_filename_title() -> None:
    assert parse_document("minutes.txt", b"plain words").title == "minutes"


def test_non_utf8_text_is_rejected() -> None:
    assert rejected("a.txt", b"caf\xe9 au lait").code == "invalid_document"


def test_binary_text_is_rejected() -> None:
    assert rejected("a.txt", b"abc\x00def").code == "invalid_document"


def test_csv_becomes_table() -> None:
    parsed = parse_document("people.csv", b"name,age\nAda,36\n")
    assert "| name | age |" in parsed.markdown and "| Ada | 36 |" in parsed.markdown


def test_docx_headings_lists_and_tables() -> None:
    parsed = parse_document("handbook.docx", make_docx())
    assert parsed.title == "Policy Handbook"
    for expected in ("# Policy Handbook", "## Leave", "- Staff receive 25 days.", "| Role | Days |"):
        assert expected in parsed.markdown


def test_xlsx_sheets_tables_and_hidden_sheets() -> None:
    parsed = parse_document("budget.xlsx", make_xlsx())
    assert "## Budget" in parsed.markdown and "| Pens | 12 |" in parsed.markdown
    assert "secret-value" not in parsed.markdown
    assert parsed.sheet_count == 1 and not parsed.truncated


def test_xlsx_row_cap_marks_truncation() -> None:
    parsed = parse_document("big.xlsx", make_xlsx(extra_rows=10), UploadLimits(max_rows_per_sheet=4))
    assert parsed.truncated and "Row9" not in parsed.markdown


def test_pdf_pages_become_headings() -> None:
    parsed = parse_document("paper.pdf", make_pdf(["Hello world from page one", "Second page text here"]))
    assert parsed.page_count == 2
    assert "## Page 1" in parsed.markdown and "Hello world from page one" in parsed.markdown
    assert "## Page 2" in parsed.markdown


def test_pdf_without_text_layer_abstains() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    buffer = io.BytesIO()
    writer.write(buffer)
    assert rejected("scan.pdf", buffer.getvalue()).code == "no_text_layer"


def test_encrypted_pdf_is_rejected() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    try:
        writer.encrypt("pw", algorithm="RC4-128")
    except Exception:
        pytest.skip("PDF encryption backend unavailable")
    buffer = io.BytesIO()
    writer.write(buffer)
    assert rejected("locked.pdf", buffer.getvalue()).code == "encrypted_document"


def test_extension_and_content_must_agree() -> None:
    assert rejected("fake.pdf", make_docx()).code == "invalid_document"
    assert rejected("fake.docx", b"%PDF-1.4 not a zip").code == "invalid_document"


def test_unsupported_types_are_rejected_with_415() -> None:
    for name in ("run.exe", "macro.xlsm", "old.doc", "old.xls", "bundle.zip"):
        error = rejected(name, b"data")
        assert error.code == "unsupported_file_type" and error.status_code == 415


def test_macro_documents_are_rejected() -> None:
    data = make_zip({"word/document.xml": b"<w/>", "word/vbaProject.bin": b"x"})
    assert rejected("macro.docx", data).code == "active_content_rejected"


def test_zip_bomb_is_rejected() -> None:
    data = make_zip({"word/document.xml": b"0" * 200_000})
    error = rejected("bomb.docx", data, max_zip_ratio=10, zip_ratio_floor_bytes=1000)
    assert error.code == "archive_limits_exceeded"


def test_oversized_upload_is_rejected_with_413() -> None:
    error = rejected("a.txt", b"x" * 11, max_bytes=10)
    assert error.code == "file_too_large" and error.status_code == 413


def test_empty_file_is_rejected() -> None:
    assert rejected("a.txt", b"").code == "invalid_document"


def test_pdf_author_and_doi_become_source_metadata() -> None:
    base = make_pdf(["Deep learning for rivers. DOI 10.1000/xyz123"])
    writer = PdfWriter(clone_from=io.BytesIO(base))
    writer.add_metadata({"/Author": "Jane Smith; Li Wei"})
    buffer = io.BytesIO()
    writer.write(buffer)

    parsed = parse_document("paper.pdf", buffer.getvalue())

    assert parsed.source_metadata is not None
    assert parsed.source_metadata["doi"] == "10.1000/xyz123"
    assert parsed.source_metadata.get("authors")
    assert "year" not in parsed.source_metadata


def test_pdf_without_bibliographic_data_has_no_source_metadata() -> None:
    parsed = parse_document("notes.pdf", make_pdf(["Just some plain meeting notes"]))

    assert parsed.source_metadata is None
