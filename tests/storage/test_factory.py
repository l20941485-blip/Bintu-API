import pytest

from bintu.storage import StorageFactory

CASES = [
    ("chunks", "bintu.rag.supabase", "SupabaseChunkRepository"),
    ("documents", "bintu.rag.supabase", "SupabaseDocumentRepository"),
    ("document_details", "bintu.rag.supabase", "SupabaseDocumentDetailRepository"),
    ("document_deletion", "bintu.rag.supabase", "SupabaseDocumentDeletionRepository"),
    ("revision_sources", "bintu.rag.supabase", "SupabaseRevisionSourceRepository"),
    ("retrieval", "bintu.rag.supabase_retrieval", "SupabaseRetrievalRepository"),
    ("api_keys", "bintu.identity.supabase", "SupabaseAPIKeyRepository"),
    ("access", "bintu.access.supabase", "SupabaseAccessRepository"),
    ("audit", "bintu.audit.supabase", "SupabaseAuditRepository"),
    ("billing", "bintu.billing.supabase", "SupabaseBillingRepository"),
    ("usage_events", "bintu.metering.supabase", "SupabaseUsageEventRepository"),
]


@pytest.mark.parametrize(("method", "module", "cls"), CASES)
def test_factory_returns_supabase_repository(method, module, cls):
    expected = getattr(__import__(module, fromlist=[cls]), cls)
    assert isinstance(getattr(StorageFactory(object()), method)(), expected)
