# Bintu-API Area B Audit: Security & Authorization

**Date:** 2026-12-22  
**Branch:** `feat/standalone-postgres-bootstrap`  
**Scope:** Area B — Authentication, authorization, API keys, MCP tool auth, SSRF, entitlements  
**Connection:** Read-only code review; no live DB queries required for Area B  

---

## Findings Table

| ID | Severity | Status | Finding | Evidence |
|----|----------|--------|---------|----------|
| B-1 | High | Fixed (fix/auth-defaults-hardening) | Default `require_auth=False` + empty `api_key` left extract/chunk endpoints unauthenticated and unmetered; default is now `True` (fail-closed) | `bintu/settings.py:201`; `bintu/security/auth.py:67-68` |
| B-2 | Low | Fixed (fix/auth-defaults-hardening) | `verify_docs_api_access` returned 503 (`auth_misconfiguration`) when `api_key` missing, revealing auth configuration state; now returns a generic 401 and logs server-side only | `bintu/security/auth.py:89-100` |
| B-3 | Medium | Confirmed | `mcp_rate_limit_identity` falls back to IP-based bucket for invalid/missing credentials, allowing unauthenticated clients to evade credential-based rate limits | `bintu/security/auth.py:421-438` |
| B-4 | Low | Confirmed | `verify_supabase_email` lacks token format validation (length, charset, scheme) that `verify_supabase_user` performs | `bintu/security/auth.py:362-398` vs `:198-207` |
| B-5 | Info | By design | `url_safety.sanitize_url` preserves URL fragments; documented as logs/provenance only, never used for fetching | `bintu/security/url_safety.py:46-47` |
| B-6 | Low | By design | `_database_key_accepted` swallows all DB lookup exceptions and falls through to shared API key check | `bintu/mcp/streamable.py:131-153` |
| B-7 | Info | By design | `search_authorized_rag_chunks` is SECURITY DEFINER, trusts `p_user_id` param; execute granted only to `service_role` | `supabase/migrations/20261202120000_bintu_v1_foundation.sql:746-850` |
| B-8 | Info | By design | `ingest_bintu_rag_revision` checks `auth.role() <> 'service_role'` for non-service callers | `supabase/migrations/20261202120000_bintu_v1_foundation.sql:592` |
| B-9 | Info | By design | `api_keys` table has only SELECT RLS policy (`api_keys_read_self`); write goes through application layer | `supabase/migrations/20261202120000_bintu_v1_foundation.sql:451-454` |
| B-10 | Info | Compat shim | `auth.uid()` / `auth.role()` return NULL on standalone Postgres (no JWT claims); expected, replaced by workstream 3 native auth | `standalone/bootstrap/00_supabase_compat.sql` |

---

## Detail

### B-1 — Default `require_auth=False` exposed extract/chunk endpoints (High) — FIXED

`Settings.require_auth` now defaults to `True` at `bintu/settings.py:201` (matching the
`from_env` default of `"true"`), so unset means auth required (fail-closed). When
`require_auth=True` and no `api_key` is configured, `verify_api_access`
(`bintu/security/auth.py:59-66`) returns 500 `auth_misconfiguration`, forcing operators
to explicitly configure a key or opt out with `REQUIRE_AUTH=false` (which emits a
startup warning at `bintu/settings.py:309-314`).

Routes using `verify_api_access` via `authenticate_scrape_caller`
(`bintu/api/dependencies.py:136-160`) now fail closed by default; `principal=None`
and skipped entitlement enforcement at `bintu/api/routes/extract.py:94-95` and
`bintu/api/routes/chunk.py:113-114` only occur when an operator explicitly disables auth.

---

### B-2 — `verify_docs_api_access` revealed auth configuration state (Low) — FIXED

`verify_docs_api_access` (`bintu/security/auth.py:89-100`) now logs the misconfiguration
server-side only (`service_key_not_configured`) and returns a generic 401 `invalid_api_key`
to callers, so it no longer distinguishes "auth not configured" from "invalid key".

**PR grouping:** merged into `fix/auth-defaults-hardening`.

---

### B-3 — MCP rate limiting falls back to IP for invalid credentials (Medium)

`mcp_rate_limit_identity` (`bintu/security/auth.py:421-438`) only creates a credential-fingerprint bucket when the presented bearer or `X-API-Key` matches `bintu_mcp_api_key` or `api_key`. Invalid or missing credentials fall through to `request.client.host` (IP-based bucket). Unauthenticated clients share a weaker IP bucket and can rotate IPs to evade limits.

**Smallest safe fix:** Reject invalid credentials with 401 before rate limiting, or route unauthenticated clients into a dedicated stricter bucket (e.g. `mcp:anonymous:<ip>` with lower limits).

**PR grouping:** `fix/mcp-rate-limit-anonymous` — standalone PR.

---

### B-4 — `verify_supabase_email` lacks token validation (Low)

`verify_supabase_user` (`bintu/security/auth.py:198-207`) validates token presence, length (<=8192), ASCII, and printable charset before calling Supabase. `verify_supabase_email` (`bintu/security/auth.py:362-398`) only strips the token and forwards it, skipping all validation. Malformed tokens reach Supabase unnecessarily.

**Smallest safe fix:** Apply the same token validation block from `verify_supabase_user` to `verify_supabase_email`.

**PR grouping:** `fix/auth-email-token-validation` — can be combined with B-1 PR.

---

### B-5 — `sanitize_url` preserves fragments (Info, by design)

`url_safety.sanitize_url` (`bintu/security/url_safety.py:46-47`) includes `parsed.fragment` in its output. The docstring explicitly states it is "for logs and provenance only; never use the result to fetch or to replace the caller's URL." The caller (`fetch_html_document`) uses the original URL, not the sanitized one, for network access.

**No fix needed.**

---

### B-6 — `_database_key_accepted` swallows DB exceptions (Low, by design)

`_database_key_accepted` (`bintu/mcp/streamable.py:131-153`) catches `Exception` from `verify_bintu_api_key`, logs a warning, and returns `False`. The caller then falls through to `verify_mcp_execution_access` (shared API key check). This is graceful degradation: if Supabase is unreachable, clients can still authenticate via the shared key.

**No fix needed.**

---

### B-7 — `search_authorized_rag_chunks` trusts `p_user_id` (Info, by design)

The function (`supabase/migrations/20261202120000_bintu_v1_foundation.sql:746-850`) is `SECURITY DEFINER`, takes `p_user_id` as a parameter, and uses it directly in WHERE clauses. Execute is revoked from `public, anon, authenticated` and granted only to `service_role`. The backend is trusted to pass the correct principal.

**No fix needed.**

---

### B-8 — `ingest_bintu_rag_revision` role check (Info, by design)

At `supabase/migrations/20261202120000_bintu_v1_foundation.sql:592`, the function raises `insufficient_privilege` when `auth.role() <> 'service_role'` and `auth.uid() is distinct from v_user_id`. On Supabase, `auth.role()` reflects the JWT role claim; service-role calls pass, user calls are scoped to their own `uid`.

**No fix needed.**

---

### B-9 — `api_keys` table RLS is SELECT-only (Info, by design)

At `supabase/migrations/20261202120000_bintu_v1_foundation.sql:451-454`, only `api_keys_read_self` (SELECT) policy exists; no INSERT/UPDATE/DELETE policy. RLS is enabled and `authenticated` has only SELECT grant. API key creation goes through the application layer (`verify_bintu_api_key` + repository), not direct SQL.

**No fix needed.**

---

### B-10 — Standalone `auth.uid()` / `auth.role()` return NULL (Info, compat shim)

The standalone bootstrap shim (`standalone/bootstrap/00_supabase_compat.sql`) implements `auth.uid()` and `auth.role()` reading from PostgreSQL GUCs (`request.jwt.claim.*`), returning NULL when unset. This is expected for plain Postgres and will be replaced by workstream 3's native auth implementation. Not a Supabase production concern.

**No fix needed.**

---

## Revised Backlog (Area B)

| Priority | PR | Branch | Description | Dependencies |
|----------|-----|--------|-------------|--------------|
| 1 | Default require_auth=True | `fix/auth-defaults-hardening` | Change `require_auth` default to `True` (fail-closed); operators must configure `BINTU_API_KEY` or explicitly opt out with a startup warning. | None |
| 2 | MCP anonymous rate-limit bucket | `fix/mcp-rate-limit-anonymous` | Reject invalid MCP credentials before rate limiting; stricter bucket for unauthenticated | None |
| 3 | Auth error-code consistency | `fix/auth-defaults-hardening` | `verify_docs_api_access` returns generic 401 and logs misconfiguration server-side when key missing. Merged into PR 1. | PR 1 |
| 4 | Supabase email token validation | `fix/auth-defaults-hardening` | Apply same token validation as `verify_supabase_user`. Merged into PR 1. | PR 1 |

---

## Definitions of Done (per PR)

- CI checks green (bintu-ci lint, tests, standalone-postgres migration job)
- No unrelated formatting churn
- Each PR includes its own tests
- Auth changes verified against read-only Supabase copy where applicable

---

## Notes

- Area B is a code review; no live DB mutations performed.
- Area A (RAG provenance) is complete and documented in `docs/audit-2026-12-21.md`.
- Standalone Postgres bootstrap files are in `standalone/bootstrap/` and `standalone/tests/` with CI in `.github/workflows/standalone-postgres.yml`.
- No implementation changes made yet for Area B. No PRs opened.
