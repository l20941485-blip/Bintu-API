"""Tests for the Supabase-backed RAG retrieval repository."""

from __future__ import annotations

import unittest
from unittest.mock import AsyncMock, Mock, patch

from bintu.rag.supabase_retrieval import SupabaseRetrievalRepository


class SupabaseRetrievalRepositoryTests(unittest.IsolatedAsyncioTestCase):
    @patch("bintu.rag.supabase_retrieval._default_embedder", return_value=None)
    async def test_search_calls_keyword_retrieval_rpc(self, _embedder) -> None:
        supabase = Mock()
        supabase.rpc = Mock(
            return_value=Mock(
                execute=AsyncMock(
                    return_value=Mock(
                        data=[
                            {
                                "chunk_id": "chunk-auth",
                                "revision_id": "revision-1",
                                "document_id": "document-1",
                                "text": "## Authentication\n\nUse an API key.",
                                "score": 1.0,
                                "source_url": "https://example.com/original",
                                "final_url": "https://example.com/final",
                                "heading_path": ["Guide", "Authentication"],
                                "access_labels": ["public"],
                                "char_start": 18,
                                "char_end": 32,
                            }
                        ]
                    )
                )
            )
        )

        repository = SupabaseRetrievalRepository(supabase)
        results = await repository.search_chunks(
            query="authentication",
            limit=5,
            access_labels=("public",),
            owner_identity="user-1",
            document_id="document-1",
        )

        supabase.rpc.assert_called_once_with(
            "search_authorized_rag_chunks",
            {
                "p_query": "authentication",
                "p_limit": 5,
                "p_access_labels": ["public"],
                "p_user_id": "user-1",
                "p_permitted_collection_ids": [],
                "p_organization_id": None,
                "p_document_id": "document-1",
            },
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].chunk_id, "chunk-auth")
        self.assertEqual(results[0].revision_id, "revision-1")
        self.assertEqual(results[0].document_id, "document-1")
        self.assertEqual(results[0].score, 1.0)
        self.assertEqual(
            results[0].heading_path,
            ("Guide", "Authentication"),
        )
        self.assertEqual(results[0].access_labels, ("public",))
        self.assertEqual(results[0].char_start, 18)
        self.assertEqual(results[0].char_end, 32)


if __name__ == "__main__":
    unittest.main(verbosity=2)
