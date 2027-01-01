import pathlib

import pytest

from bintu.rag import supabase_retrieval as sr
from bintu.rag.embedding import EMBEDDING_MODEL_NAME, FastEmbedEmbedder
from bintu.rag.embedding_edge import EdgeFunctionEmbedder

_KEYS = (
    "RAG_HYBRID_RETRIEVAL_ENABLED",
    "BINTU_EMBEDDING_PROVIDER",
    "BINTU_DATABASE_URL",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
)


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for key in _KEYS:
        monkeypatch.delenv(key, raising=False)


def _enable(monkeypatch):
    monkeypatch.setenv("RAG_HYBRID_RETRIEVAL_ENABLED", "true")


def _supabase(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "k")


def test_disabled_by_default():
    assert sr._default_embedder() is None


def test_database_url_selects_local(monkeypatch):
    _enable(monkeypatch)
    monkeypatch.setenv("BINTU_DATABASE_URL", "postgresql://x")
    assert isinstance(sr._default_embedder(), FastEmbedEmbedder)


def test_supabase_selects_edge(monkeypatch):
    _enable(monkeypatch)
    _supabase(monkeypatch)
    assert isinstance(sr._default_embedder(), EdgeFunctionEmbedder)


def test_explicit_provider_wins(monkeypatch):
    _enable(monkeypatch)
    _supabase(monkeypatch)
    monkeypatch.setenv("BINTU_DATABASE_URL", "postgresql://x")
    monkeypatch.setenv("BINTU_EMBEDDING_PROVIDER", "edge")
    assert isinstance(sr._default_embedder(), EdgeFunctionEmbedder)


def test_dockerfile_prefetches_default_model():
    dockerfile = pathlib.Path(__file__).resolve().parents[2] / "Dockerfile"
    assert EMBEDDING_MODEL_NAME in dockerfile.read_text(encoding="utf-8")
