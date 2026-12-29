from __future__ import annotations

from typing import Any

from bintu.rag.answer import RagAnswerService
from bintu.rag.observability import LoggingRagAnswerObserver
from bintu.rag.retrieval import RagRetrievalService
from bintu.storage import StorageFactory


def build_rag_answer_service(supabase_client: Any) -> RagAnswerService:
    repository = StorageFactory(supabase_client).retrieval()
    retrieval = RagRetrievalService(repository)
    return RagAnswerService(
        retrieval,
        revision_source_repository=StorageFactory(supabase_client).revision_sources(),
        observer=LoggingRagAnswerObserver(),
    )
