"""The latest ingest functions must persist revision source text."""

from __future__ import annotations

from pathlib import Path

import pytest

MIGRATIONS = Path(__file__).resolve().parents[1] / "supabase" / "migrations"


def latest_definition(function_name: str) -> str:
    marker = f"create or replace function public.{function_name}("
    body = ""
    for path in sorted(MIGRATIONS.glob("*.sql")):
        text = path.read_text(encoding="utf-8")
        index = text.find(marker)
        while index != -1:
            end = text.find("create or replace function", index + len(marker))
            body = text[index : end if end != -1 else len(text)]
            index = text.find(marker, index + len(marker))
    return body


@pytest.mark.parametrize("name", ["ingest_rag_revision", "ingest_bintu_rag_revision"])
def test_latest_ingest_function_persists_source_text(name: str) -> None:
    body = latest_definition(name)
    assert body, f"{name} is not defined"
    assert "p_revision->>'source_text'" in body
    assert "source_text = excluded.source_text" in body
