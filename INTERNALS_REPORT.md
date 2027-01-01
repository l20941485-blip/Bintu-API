# Bintu API Internals Report (read-only inspection)

## 1. Architecture map
- bintu/api/routes/rag.py — REST RAG endpoints (answer, ingest, doc mgmt).
- bintu/api/routes/documents.py — REST document upload.
- bintu/mcp/streamable.py — MCP HTTP transport + tool routing.
- bintu/mcp/assistant.py — assist + knowledge MCP tools.
- bintu/rag/ingestion_workflow.py — URL ingest orchestration.
- bintu/rag/ingestion.py — RagIngestionService.
- bintu/rag/answer.py — RagAnswerService (extractive).
- bintu/rag/retrieval.py — retrieval service.
- bintu/rag/supabase_retrieval.py — Supabase RPC retrieval.
- bintu/rag/rerank.py — optional rerank.
- bintu/rag/repositories.py / supabase.py — chunk/doc persistence.
- bintu/integrations/supabase.py — execute_supabase_rpc.
- supabase/migrations — SQL schema/functions.

## 2. Flow traces
(a) Ingest URL REST: routes/rag.py ingest -> fetch_and_extract (bintu/api/scrape_adapter.py) -> split_semantic_chunks (bintu/extraction/rag_chunking.py) -> ingest_url_to_knowledge_core (bintu/rag/ingestion_workflow.py) -> RagIngestionService.ingest -> SupabaseChunkRepository -> _embed_ingested_chunks (best-effort).
(b) add_knowledge MCP: mcp/assistant.py -> same ingestion workflow (UNVERIFIED exact call; inspect).
(c) File upload: routes/documents.py -> parsers -> ingestion (UNVERIFIED).
(d) Refresh: routes/rag.py refresh -> ingestion_workflow refresh (UNVERIFIED).
(e) list/inspect/delete: routes/rag.py -> SupabaseDocumentRepository etc.
(f) ask REST: routes/rag.py answer_question -> RagAnswerService.answer -> SupabaseRetrievalRepository -> RPC search_authorized_rag_chunks[_hybrid] -> sentence scoring -> optional rerank -> citation + verify_citation.
(g) ask_knowledge MCP: mcp/assistant.py -> RagAnswerService.answer.
(h) assist: mcp/assistant.py assist tool -> rule-based routing (no model call; UNVERIFIED full path).

## 3. REST vs MCP differences
- REST constructs RagAnswerService with revision_source_repository + observer (rag.py:135,233,401); MCP constructs with retrieval only (assistant.py:1103).
- MCP skips REST auth/rate-limit/quota/enforcement/audit/metering in many paths (UNVERIFIED exact); REST calls enforce_entitlement, rate_limiter, queue_usage_event, record_*_audit.

## 4. Flags table (selected)
See grep os.getenv/os.environ. Key RAG flags:
- RAG_ANSWER_MODE default legacy (rerank.py:20) gates rerank.
- RAG_HYBRID_RETRIEVAL_ENABLED default off (supabase_retrieval.py:20) gates hybrid.
- RAG_RERANK_MODEL default ms-marco-MiniLM-L-12-v2 (rerank.py:11).
- RAG_RERANK_CACHE (rerank.py:12).
- RAG_RERANK_LOW default 0.05 (rerank.py:24).
- RAG_RERANK_HIGH default 0.35 (rerank.py:28).
- RAG_RERANK_CONCURRENCY default 1 (rerank.py:109).
- RAG_RERANK_POOL default 12 (rerank.py:117).
- RAG_RERANK_FETCH default 24 (answer.py:263).
- SUPABASE_RPC_TIMEOUT_SECONDS (integrations/supabase.py:23).
- BINTU_ENFORCE_QUOTAS (metering/enforcement.py:32).
- BINTU_ENTITLEMENT_FAIL_MODE default open (metering/enforcement.py:16).
- BINTU_AUDIT_HASH_KEY (audit/hooks.py:15).
- REQUIRE_AUTH default true (settings.py:281,306).
Full list in settings.py:269-306.

## 5. SQL and tenancy findings
Migrations under supabase/migrations. UNVERIFIED details; inspect for tables, search_authorized_rag_chunks/_hybrid, tenant filters, chunk embedding handling, indexes. (Need manual read.)

## 6. Risks
- High: MCP RagAnswerService lacks revision_source_repository/observer (assistant.py:1103) -> citation verification may differ.
- High: execute_supabase_rpc only maps TimeoutError (integrations/supabase.py) -> Postgrest APIError/malformed UUID can surface as 500/MCP error.
- Medium: hybrid default off; rerank default legacy.
- Low: duplicated RagAnswerService construction.

## 7. Open-question answers
- assist: rule-based routing, no model (assistant.py; UNVERIFIED exact code path).
- No generative model in answer path; answers are extracted source sentences (answer.py).
- Ingest dedup: document ID hash of canonical URL/source type/user/org/collection; content_sha256 stored; UNVERIFIED whether used for dedup.
- Chunks without embeddings: hybrid function handling UNVERIFIED (inspect migration).
- REST answer routes pass payload.limit (rag.py:143,241,409); schema default 5 (schemas.py:294,333).
- RagAnswerService constructions: rag.py:135,233,401 (same args) vs assistant.py:1103 (fewer args).
- Tests: tests/ directory; UNVERIFIED coverage mapping.

## 8. UNVERIFIED
- Exact MCP ingest/refresh/list/delete/assist code paths.
- Migration SQL details.
- Test coverage per flow.
- Whether content_sha256 dedups.
- execute_supabase_rpc call sites mapping.
- Import cycles exact lines.
Verify by reading corresponding files and migrations.
