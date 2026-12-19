"""Format detection and pre-parse safety checks for uploaded files."""

from __future__ import annotations

import io
import zipfile
from pathlib import PurePosixPath

from bintu.documents.errors import DocumentRejected
from bintu.documents.limits import UploadLimits

SUPPORTED_EXTENSIONS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".xlsx": "xlsx",
    ".md": "markdown",
    ".markdown": "markdown",
    ".txt": "text",
    ".csv": "csv",
}
_ZIP_MARKERS = {"docx": "word/document.xml", "xlsx": "xl/workbook.xml"}


def safe_filename(filename: str) -> str:
    name = PurePosixPath((filename or "").replace("\\", "/")).name.strip()
    return name[:200]


def inspect_zip(data: bytes, limits: UploadLimits) -> list[str]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise DocumentRejected(
            "invalid_document", "The file is not a valid Office document."
        ) from exc
    infos = archive.infolist()
    if len(infos) > limits.max_zip_entries:
        raise DocumentRejected(
            "archive_limits_exceeded", "The document contains too many parts."
        )
    total = 0
    for info in infos:
        if info.flag_bits & 0x1:
            raise DocumentRejected(
                "encrypted_document", "Encrypted documents are not supported."
            )
        parts = PurePosixPath(info.filename).parts
        if info.filename.startswith("/") or ".." in parts:
            raise DocumentRejected(
                "invalid_document", "The document contains unsafe part names."
            )
        total += info.file_size
        if total > limits.max_zip_uncompressed_bytes:
            raise DocumentRejected(
                "archive_limits_exceeded", "The document expands beyond the allowed size."
            )
        if info.file_size > limits.zip_ratio_floor_bytes or (
            info.file_size > 0 and info.compress_size == 0
        ):
            ratio = info.file_size / max(info.compress_size, 1)
            if ratio > limits.max_zip_ratio:
                raise DocumentRejected(
                    "archive_limits_exceeded",
                    "The document has a suspicious compression ratio.",
                )
    return [info.filename for info in infos]


def detect_format(filename: str, data: bytes, limits: UploadLimits) -> str:
    name = safe_filename(filename)
    extension = PurePosixPath(name).suffix.lower()
    fmt = SUPPORTED_EXTENSIONS.get(extension)
    if fmt is None:
        raise DocumentRejected(
            "unsupported_file_type",
            "This file type is not supported.",
            hint="Supported: .pdf, .docx, .xlsx, .md, .txt, .csv. "
            "Macro-enabled and legacy Office formats are not accepted.",
            status_code=415,
        )
    if len(data) > limits.max_bytes:
        raise DocumentRejected(
            "file_too_large",
            "The file exceeds the maximum upload size.",
            hint=f"Maximum size is {limits.max_bytes} bytes.",
            status_code=413,
        )
    if not data:
        raise DocumentRejected("invalid_document", "The file is empty.")

    if fmt == "pdf":
        if b"%PDF-" not in data[:1024]:
            raise DocumentRejected(
                "invalid_document", "The file content does not match its PDF extension."
            )
    elif fmt in _ZIP_MARKERS:
        names = inspect_zip(data, limits)
        if _ZIP_MARKERS[fmt] not in names:
            raise DocumentRejected(
                "invalid_document", f"The file content does not match its .{fmt} extension."
            )
        if any(part.lower().endswith("vbaproject.bin") for part in names):
            raise DocumentRejected(
                "active_content_rejected",
                "Documents containing macros are not accepted.",
            )
    elif b"\x00" in data[:8192]:
        raise DocumentRejected(
            "invalid_document", "The file appears to be binary, not text."
        )
    return fmt
