"""Backend-neutral access to Bintu repositories.

Today every method returns the Supabase-backed implementation. A Postgres
backend can be selected here later without touching routes or services.
"""

from __future__ import annotations

from typing import Any


class StorageFactory:
    def __init__(self, client: Any) -> None:
        self._client = client

    def chunks(self):
        from bintu.rag.supabase import SupabaseChunkRepository

        return SupabaseChunkRepository(self._client)

    def documents(self):
        from bintu.rag.supabase import SupabaseDocumentRepository

        return SupabaseDocumentRepository(self._client)

    def document_details(self):
        from bintu.rag.supabase import SupabaseDocumentDetailRepository

        return SupabaseDocumentDetailRepository(self._client)

    def document_deletion(self):
        from bintu.rag.supabase import SupabaseDocumentDeletionRepository

        return SupabaseDocumentDeletionRepository(self._client)

    def revision_sources(self):
        from bintu.rag.supabase import SupabaseRevisionSourceRepository

        return SupabaseRevisionSourceRepository(self._client)

    def retrieval(self):
        from bintu.rag.supabase_retrieval import SupabaseRetrievalRepository

        return SupabaseRetrievalRepository(self._client)

    def embedding_store(self, **kwargs: Any):
        from bintu.rag.embedding_store import SupabaseEmbeddingStore

        return SupabaseEmbeddingStore(supabase_client=self._client, **kwargs)

    def api_keys(self):
        from bintu.identity.supabase import SupabaseAPIKeyRepository

        return SupabaseAPIKeyRepository(self._client)

    def access(self):
        from bintu.access.supabase import SupabaseAccessRepository

        return SupabaseAccessRepository(self._client)

    def audit(self):
        from bintu.audit.supabase import SupabaseAuditRepository

        return SupabaseAuditRepository(self._client)

    def billing(self):
        from bintu.billing.supabase import SupabaseBillingRepository

        return SupabaseBillingRepository(self._client)

    def usage_events(self):
        from bintu.metering.supabase import SupabaseUsageEventRepository

        return SupabaseUsageEventRepository(self._client)
