"""Resource limits applied to every uploaded document."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UploadLimits:
    max_bytes: int = 25 * 1024 * 1024
    max_text_chars: int = 5_000_000
    max_pdf_pages: int = 500
    max_sheets: int = 50
    max_rows_per_sheet: int = 20_000
    max_total_cells: int = 500_000
    max_zip_entries: int = 2_000
    max_zip_uncompressed_bytes: int = 200 * 1024 * 1024
    max_zip_ratio: int = 100
    zip_ratio_floor_bytes: int = 1024 * 1024


DEFAULT_LIMITS = UploadLimits()
