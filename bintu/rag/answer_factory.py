from __future__ import annotations

from typing import Any

from bintu.rag.answer import RagAnswerService
from bintu.rag.observability import LoggingRagAnswerObserver
from bintu.rag.retrieval import RagRetrievalService
from bintu.rag.supabase import SupabaseRevisionSourceRepository
from bintu.rag.supabase_retrieval import SupabaseRetrievalRepository


def build_rag_answer_service(supabase_client: Any) -> RagAnswerService:
    repository = SupabaseRetrievalRepository(supabase_client)
    retrieval = RagRetrievalService(repository)
    return RagAnswerService(
        retrieval,
        revision_source_repository=SupabaseRevisionSourceRepository(supabase_client),
        observer=LoggingRagAnswerObserver(),
    )
