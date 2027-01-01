# Bintu-API Configuration Audit Report

Read-only audit. No code changed, nothing installed, no secret values printed.
Every claim cites `file:line`. Anything not verified from the working tree is marked UNVERIFIED.

## Method

Searched the working tree (not git history) for `os.getenv`/`os.environ`, route auth, Dockerfile, render.yaml, docker-compose.yml, requirements, .env files, .gitignore, and untracked files. Working tree has uncommitted edits (`bintu/api/routes/rag.py`, `bintu/mcp/assistant.py`) and untracked files (`INTERNALS_REPORT.md`, `bintu/rag/answer_factory.py`, `bintu_map.txt`, `evals/post_rerank_run.txt`, `evals/post_rerank_unscoped.txt`, `inspect_aspects.txt`, `inspect_full.txt`, `map_bintu.py`).

## 1. Settings and defaults

`bintu/settings.py` owns app config; `load_dotenv(repo-root/.env)` at settings.py:16. `Settings.from_env` at settings.py:267-294 reads every app env var via `os.getenv`.

### Env var table (name | default | where used | secret?)

| Env var | Default | Where used | Secret? |
|---|---|---|---|
| `BINTU_API_KEY` | `""` | settings.py:176,269; auth.py:69-96 | yes |
| `BINTU_MCP_API_KEY` | `""` | settings.py:177,270; auth.py:115-134 | yes |
| `SUPABASE_URL` | `""` | settings.py:178,271; supabase.py:38 | no (URL) |
| `SUPABASE_ANON_KEY` | `""` | settings.py:179,272; auth.py:225,282,393 | yes |
| `SUPABASE_SERVICE_ROLE_KEY` | `""` | settings.py:180,273; supabase.py:38,48 | yes |
| `CACHE_TTL_SECONDS` | `86400` | settings.py:22,187,274-276 | no |
| `REDIS_URL` | `""` | settings.py:188,277; rate_limit.py:133 | yes (may contain password) |
| `OAUTH_RESOURCE_URL` | `""` | settings.py:189,278; auth.py:44-46 | no |
| `OAUTH_AUTHORIZATION_SERVERS` | `""` | settings.py:190,279; discovery.py:108 | no |
| `RENDER_JS_ENABLED` | `False` | settings.py:195,280; extract.py:133 | no |
| `REQUIRE_AUTH` | `"true"` | settings.py:201,281-282; auth.py:69 | no |
| `BOT_INFO_URL` | `""` | settings.py:207,283 | no |
| `CONTACT_EMAIL` | `""` | settings.py:208,284 | no |
| `ROBOTS_MODE` | `"enforce"` | settings.py:211,285-286 | no |
| `ROBOTS_CACHE_TTL_SECONDS` | `3600` | settings.py:213,286 | no |
| `CORS_ALLOWED_ORIGINS` | `""` | settings.py:216,287-288; main.py:133 | no |
| `ALLOWED_PORTS` | `""` | settings.py:221,288-289 | no |
| `QUALITY_POLICY_MODE` | `"observe"` | settings.py:222,289-290 | no |
| `QUALITY_MINIMUM_SCORE` | `0.0` | settings.py:223,290-291 | no |
| `QUALITY_MIN_EXTRACTED_TOKENS` | `0` | settings.py:224,291-292 | no |
| `QUALITY_MIN_YIELD_RATIO` | `0.0` | settings.py:225,292-293 | no |
| `MAX_HTML_BYTES` | `4194304` | settings.py:183,293-294 | no |
| `BINTU_ENFORCE_QUOTAS` | `false` | enforcement.py:31-32 (not in Settings) | no |
| `BINTU_ENTITLEMENT_FAIL_MODE` | `"open"` | enforcement.py:15-16 (not in Settings) | no |
| `SUPABASE_RPC_TIMEOUT_SECONDS` | `15.0` | integrations/supabase.py:22-30 | no |
| `BINTU_AUDIT_HASH_KEY` | random per-process | audit/hooks.py:14-17 | yes |
| `RENDER_GIT_COMMIT` | unset | api/routes/health.py:29 | no |
| `RENDER_SERVICE_NAME` | unset | api/routes/health.py:30 | no |
| `BINTU_STRICT_STARTUP` | unset (false) | main.py:237 | no |
| `PORT` | `10000` (Dockerfile ENV) | Dockerfile:24,80 | no |
| `RAG_RERANK_MODEL` | `ms-marco-MiniLM-L-12-v2` | rag/rerank.py:11 | no |
| `RAG_RERANK_CACHE` | `<tmp>/flashrank` | rag/rerank.py:12-14 | no |
| `RAG_ANSWER_MODE` | `"legacy"` | rag/rerank.py:20 | no |
| `RAG_RERANK_LOW/HIGH` | `0.05/0.35` | rag/rerank.py:24,28 | no |
| `RAG_RERANK_CONCURRENCY/POOL` | `1/12` | rag/rerank.py:109,116-117 | no |
| `RAG_RERANK_FETCH` | `24` | rag/answer.py:263 | no |
| `RAG_HYBRID_RETRIEVAL_ENABLED` | `false` | rag/supabase_retrieval.py:20 | no |
| `EMBEDDING_FUNCTION_REGION` | unset | rag/supabase_retrieval.py:27 | no |

Non-app `os.getenv`/`os.environ` uses (scripts/evals/tests only, not production serving): scripts/smoke_check.py:140-142,254-255; examples/rest_python.py:8-9; examples/mcp_python.py:8-9; evals/*; tests/*.

### Defaults unsafe for production
- `BINTU_ENFORCE_QUOTAS` defaults `false` (enforcement.py:31-32): plan quotas not enforced unless explicitly enabled. `.env.example:89-90` and `render.yaml:38-39` both set `"false"`.
- `BINTU_ENTITLEMENT_FAIL_MODE` defaults `"open"` (enforcement.py:15-16): entitlement/storage check failures allow the request (enforcement.py:62-64, 74-78, 129-131, 142-144). Not listed in `.env.example`.
- `REQUIRE_AUTH=true` with no `BINTU_API_KEY` yields `500 auth_misconfiguration` (fail-closed, auth.py:69-76). But `REQUIRE_AUTH=false` disables auth entirely: `verify_api_access` returns early when no key (auth.py:77-78), so extract/chunk accept unauthenticated traffic.
- `CORS_ALLOWED_ORIGINS` defaults `""` (no origins) — secure-by-default but may block intended UI (main.py:131-137).
- Absent `REDIS_URL`, rate limiting is per-process only (rate_limit.py:133-140).

### .env.example / docs parity
`.env.example` lists: `BINTU_API_KEY`, `BINTU_MCP_API_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `CACHE_TTL_SECONDS`, `REDIS_URL`, `RENDER_JS_ENABLED`, `REQUIRE_AUTH`, `PORT`, `BINTU_AUDIT_HASH_KEY`, plus commented `CORS_ALLOWED_ORIGINS`/`ALLOWED_PORTS`/`BOT_INFO_URL`/`CONTACT_EMAIL`/`ROBOTS_MODE`/`QUALITY_POLICY_MODE`/`OAUTH_*`/`RAG_HYBRID_RETRIEVAL_ENABLED`/`EMBEDDING_FUNCTION_REGION` and `BINTU_ENFORCE_QUOTAS` (.env.example:17-90).
- Missing from `.env.example`: `BINTU_STRICT_STARTUP`, `FORWARDED_ALLOW_IPS`, `MAX_HTML_BYTES`, `QUALITY_POLICY` (note: `_quality_policy_env` reads `QUALITY_POLICY` settings.py:66-74 but `Settings` never assigns it; `quality_policy` field settings.py:212 is dead).
- `render.yaml` envVars (lines 15-49) cover the Supabase/API keys, `REQUIRE_AUTH`, `BINTU_STRICT_STARTUP`, `FORWARDED_ALLOW_IPS`, `REDIS_URL`, `BINTU_ENFORCE_QUOTAS=false`, `RENDER_JS_ENABLED=false`, VITE_*; missing `CACHE_TTL_SECONDS`, `CORS_ALLOWED_ORIGINS`, `ROBOTS_MODE`, `QUALITY_POLICY_MODE`, `MAX_HTML_BYTES`.
- `docs/DEPLOYMENT.md:34-48` documents names that do not exist in code: `API_KEY`, `MCP_API_KEY`, `RAPIDAPI_PROXY_SECRET` (code uses `BINTU_API_KEY`/`BINTU_MCP_API_KEY`; no `RAPIDAPI_PROXY_SECRET` os.getenv in source). PARTIAL MATCH.

## 2. Auth and exposure

**REQUIRE_AUTH default:** `"true"` (settings.py:281). Code path that disables auth: `REQUIRE_AUTH=false` → `verify_api_access` returns early when `api_key` empty (auth.py:77-78), and `authenticate_scrape_caller` falls through to `verify_shared` which then allows unauthenticated access (dependencies.py:159).

**Route auth summary:**
- Public (no auth): `/healthz` (health.py:25), `/version` (health.py:39), `/healthz/deep` (health.py:54), `/robots.txt` (discovery.py:82), `/llms.txt` (discovery.py:87), `/.well-known/oauth-protected-resource` (discovery.py:103), `OPTIONS /` (main.py:186-190), SPA static fallback (main.py:214-232), `GET /mcp` + `initialize`/`tools/list`/`ping` (streamable.py:746-750, 643-713).
- API-key (`X-API-Key`): `GET /api/v1/scrape/text` (extract.py:55-68), `POST /api/v1/scrape/chunks` (chunk.py:80-92), `POST /api/v1/rag/answers` (rag.py:88-97), `POST /api/v1/rag/docs/*` (rag.py:364-373 + `verify_docs_api_access` at rag.py:380,467).
- Supabase bearer: `POST /api/v1/mobile/scrape/text` (extract.py:176-185), all `/api/v1/mobile/rag/*` (rag.py:185+), `/admin/v1/*` requiring user session (admin.py:54-64).
- `/metrics` requires `verify_api_access` (main.py:180-184).

**/docs, /openapi.json, /redoc:** FastAPI created with defaults; not disabled in main.py:106-112, and `verify_docs_api_access` (auth.py:99-112) is only used on `/api/v1/rag/docs/*` routes, not on `/docs` itself. → `/docs`, `/openapi.json`, `/redoc` are exposed unauthenticated in production, leaking the full route schema. PASS for route-level auth on data paths; RISK for docs/schema exposure.

**API-key handling:** shared `BINTU_API_KEY` held in memory plain (settings.py:176,269) and compared with `hmac.compare_digest` (auth.py:54-55); never hashed at rest by the app. Per-user database keys are SHA-256 hashed at rest and compared with `hmac.compare_digest` (api_keys.py:29,36-39). No key values logged: rejections log header presence only (auth.py:85-88); `rate_limit_identity` returns a SHA-256 fingerprint only (auth.py:418-424); `_presented_credential` docstring says raw credentials never logged/stored (auth.py:428). `admin_api_key_created` logs `api_key_id`, not the secret (admin.py:156-161).

## 3. HTTP hardening

- **CORS:** `CORSMiddleware` with `allow_credentials=True` (main.py:134) and `allow_origins` from the explicit allowlist only (main.py:133; `cors_origin_allowlist` settings.py:234-237). Wildcard rejected at startup (settings.py:244-245). Default `CORS_ALLOWED_ORIGINS=""` → no credentialed origins. Production origins not set in `render.yaml` — UNVERIFIED whether the UI origin is configured.
- **Trusted proxy / client identity:** `render.yaml` runs uvicorn with `--proxy-headers --forwarded-allow-ips='100.64.0.0/10'` (render.yaml:9) and `FORWARDED_ALLOW_IPS=100.64.0.0/10` (render.yaml:29). Unauthenticated rate-limit identity falls back to `request.client.host` (auth.py:424), which with proxy-headers reflects `X-Forwarded-For` from the trusted Render range. A non-Render host accepting arbitrary `X-Forwarded-For` could be spoofed — deployment topology UNVERIFIED.
- **Security headers:** HSTS, `nosniff`, `DENY`, `no-referrer`, Permissions-Policy set on every response (main.py:146-159). No Content-Security-Policy — UNVERIFIED whether required.
- **Request size limits:** upstream HTML capped at `max_html_bytes` 4 MiB (settings.py:183,293; bounded 1-16 MiB); `/mcp` body capped at 64 KiB (mcp/protocol.py:88-103). No global ASGI/REST request size cap found — UNVERIFIED (platform edge may enforce).
- **Request timeouts:** no global request timeout middleware. Per-fetch `request_timeout_seconds=10.0` split across addresses (fetcher.py:607,855); render proxy timeout equals it (render/proxy.py:31); Supabase RPC default 15 s (integrations/supabase.py:22-30); entitlement RPC hardcoded 3 s (enforcement.py:40).

## 4. Rate limiting and state

`application.state.rate_limiter = create_rate_limiter(settings)` (main.py:139). Factory returns `RedisRateLimiter` when `REDIS_URL` set and redis importable, else in-process `BurstRateLimiter` (rate_limit.py:131-140).
- `BurstRateLimiter` state is a per-process `dict[str, deque]` (rate_limit.py:39,43-69). With more than one worker/instance and no Redis, each process enforces its own 60 req/60 s window independently — effective limit multiplies by worker count. Redis failures degrade to in-process fallback via circuit breaker (rate_limit.py:97-115).
- Other process-local state (lost on restart, not shared): `app.state.cache` `TTLCache` 64-entry in-memory (main.py:140; scraper/cache.py:14-48); `app.state.reader_store` `SnapshotStore` in-memory, 16 docs/256 handles, 600 s TTL (main.py:142; reader/store.py:36-52, 148-143); rerank `_SCORE_CACHE` dict (512 entries) and global `_ranker` (rerank.py:106-107, 16-17); auth JWKS clients and confirmed-user cache (auth.py:148-149, 188-207).

## 5. Deployment

**Dockerfile:**
- Base image `python:3.12-slim-bookworm` (Dockerfile:19), after `node:22-alpine` web-builder stage (Dockerfile:1).
- Non-root user `bintu` uid 10001 (Dockerfile:76-77); `USER bintu` (Dockerfile:77).
- Single Uvicorn worker, no `--workers`: `uvicorn main:app --host 0.0.0.0 --port "${PORT:-10000}" --no-access-log` (Dockerfile:83). Binds all interfaces.
- `EXPOSE 10000`; `PORT=10000` env (Dockerfile:24,80). Compose overrides `PORT=8000` and binds `127.0.0.1:8000:8000` (docker-compose.yml:10-12).
- Build-time reranker model download via flashrank into `/opt/flashrank` (Dockerfile:63-65); Chromium installed via playwright (Dockerfile:69).
- `/opt/flashrank` is `chmod -R a+rX` (Dockerfile:65) — readable/executable, not writable by `bintu` at runtime; writable cache directory UNVERIFIED (`rerank.py:12` falls back to tempdir if unset, but image sets `RAG_RERANK_CACHE=/opt/flashrank`).

**render.yaml:**
- `plan: free` (render.yaml:5); `healthCheckPath: /healthz` (render.yaml:10); port `$PORT` (render.yaml:9).
- `startCommand` includes proxy-headers and restricted forwarded-allow-ips (render.yaml:9). Build uses `playwright install --with-deps` (render.yaml:7) which drifts from the Dockerfile's manual Debian libs (Dockerfile:31-55,69) — UNVERIFIED which path production uses.

**Dependency pinning:** most requirements pinned with `==` (requirements.txt:1-10,12-21), but `python-dotenv` and `email-validator` unpinned (requirements.txt:11,13). `PySocks` is not listed, so no PySocks/urllib3 warning applies to declared deps; transitive tree not audited — UNVERIFIED.

## 6. Secrets hygiene

- `.gitignore` covers `.env` (line 8). No `*.pem`/`*.key`/`id_rsa` patterns, so key files are not explicitly ignored.
- Working-tree scan for hard-coded credentials found only test/example fixtures (not production secrets): `tests/mcp/test_mcp_streamable.py:459,480,508,524,549,790,849`, `tests/config/test_cli.py:8-12` (`super-secret-api-key-value`), `tests/security/test_service_api_access.py:43-55`, `tests/observability/test_health_build_metadata.py:67-68`, plus placeholders in `scripts/smoke_check.py:5,10`. `examples/*` read keys from env (examples/rest_python.py:8-9). No URLs with embedded credentials found.
- Untracked `evals/post_rerank_run.txt` (73 bytes): "could not resolve documents ['D1', 'D2', 'D3']; rerun or use --unscoped" — no sensitive content.
- Untracked `inspect_full.txt`: code/index listing; grep for secret patterns matched only code identifiers (e.g. `find_api_key`), no secret values. `evals/post_rerank_unscoped.txt`, `inspect_aspects.txt`, `map_bintu.py`, `bintu_map.txt` not individually inspected for content.

## 7. Logging and observability

- Requests logged: `request_id`, method, route, status_code, duration_ms (observability.py:310-317); no bodies, URLs, or keys. `httpx`/`httpcore` silenced to WARNING to avoid leaking upstream URLs (main.py:44-45).
- Errors logged: `error_type` only (observability.py:289-293). Extraction logs use `url_hash` (truncated SHA-256), never raw URLs (observability.py:128-141, 164-174).
- Usage dead-letter logs event JSON including `identity`/`feature`/quantity but not keys or bodies (usage.py:24-36, 41-44, 63-66).
- Health/readiness: `/healthz` returns `ok`, version, commit, environment with **no dependency checks** (health.py:25-36) — liveness only. `/healthz/deep` checks `scrape_cache_schema` readiness against Supabase (health.py:54-88). `/version` exposes runtime caps (health.py:39-51). `/metrics` requires API key (main.py:180-184).

## 8. Supabase client config

- Runtime persistence client uses the **service-role key** (`supabase_url` + `supabase_service_role_key`) — privileged, not the anon key (integrations/supabase.py:36-48; main.py:58-61). Anon key used only for user-session verification against Supabase `/auth/v1/user` (auth.py:280-283, 390-394).
- RPC timeout default **15 s** from `SUPABASE_RPC_TIMEOUT_SECONDS` (integrations/supabase.py:22-30); `execute_supabase_rpc` wraps the call in `asyncio.wait_for` with **no retry** (integrations/supabase.py:69-81). Entitlement/storage RPCs use hardcoded 3 s `httpx` timeouts, one attempt, no retry (enforcement.py:40,102).
- Retry behaviour: entitlement/storage failures either raise 503 (fail-closed) or silently allow the request (fail-open), controlled by `BINTU_ENTITLEMENT_FAIL_MODE` default `"open"` (enforcement.py:15-16, 62-78, 129-144).

## Ranked top 10 risks

1. **High** — `/docs`, `/openapi.json`, `/redoc` exposed unauthenticated, leaking the full API schema (main.py:106-112; auth.py:99-112 unused there). Fix: disable docs in production or gate them behind `verify_docs_api_access`.
2. **High** — `REQUIRE_AUTH=false` disables auth entirely when `BINTU_API_KEY` is unset (auth.py:77-78; verify_api_access early return). Fix: remove the open path or reject `REQUIRE_AUTH=false` at strict startup (main.py:237).
3. **High** — Quotas default off (`BINTU_ENFORCE_QUOTAS=false`, enforcement.py:31-32) and entitlement checks fail open (`BINTU_ENTITLEMENT_FAIL_MODE="open"`, enforcement.py:15-16). Fix: default both to enforce/fail-closed.
4. **High** — App runtime Supabase client uses the service-role key (integrations/supabase.py:36-48); leakage grants full database access. Fix: least-privilege DB credentials and rotation plan.
5. **Medium** — Rate limiter is per-process unless `REDIS_URL` set; multi-worker/multi-instance multiplies the limit (rate_limit.py:131-140). Fix: require Redis-backed limiter or document per-worker effective limits.
6. **Medium** — Process-local cache, reader snapshots, rerank cache, and JWKS state are lost on restart and not shared across instances (main.py:140-142; reader/store.py:36-52; rerank.py:106-107; auth.py:148-149). Fix: shared store or treat all as ephemeral per-instance.
7. **Medium** — No global REST request-size cap or request timeout; only MCP 64 KiB (mcp/protocol.py:88) and per-fetch limits. Fix: add ASGI size/timeout middleware; confirm platform edge limits.
8. **Low** — CORS allowlist empty by default with credentials enabled; production origins not configured in render.yaml (main.py:131-137; render.yaml). Fix: document and set `CORS_ALLOWED_ORIGINS`.
9. **Low** — `python-dotenv` and `email-validator` unpinned (requirements.txt:11,13). Fix: pin all dependencies.
10. **Low** — Test/example dummy keys committed (tests/config/test_cli.py:8-12) and placeholder values in scripts (scripts/smoke_check.py:5,10). Fix: keep fixtures clearly fake; rotate if any real value was ever committed.
