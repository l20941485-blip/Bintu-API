#!/usr/bin/env bash
# inspect_bintu.sh - read-only inspection of the Bintu app (no writes except ./inspect_out)
# Usage:  bash inspect_bintu.sh [--tests] [--web] [--live URL]
#   --tests     run the Python test suite
#   --web       run web checks (npm run verify)
#   --live URL  run the dynamic audit against a deployed /mcp endpoint (needs BINTUAPIKEY)
set -u
ROOT="$(pwd)"
OUT="$ROOT/inspect_out"
RUN_TESTS=0; RUN_WEB=0; LIVE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --tests) RUN_TESTS=1 ;;
    --web)   RUN_WEB=1 ;;
    --live)  shift; LIVE="${1:-}" ;;
  esac
  shift
done
rm -rf "$OUT"; mkdir -p "$OUT"
EXC='--exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv --exclude-dir=venv --exclude-dir=__pycache__ --exclude-dir=dist --exclude-dir=build --exclude-dir=inspect_out --exclude-dir=auditout'
mask() { sed -E 's/([A-Za-z0-9_\-]{4})[A-Za-z0-9_\-]{8,}/\1****/g'; }
sec() { printf '\n===== %s =====\n' "$1" | tee -a "$OUT/summary.txt"; }

sec "1. ENVIRONMENT"
{ date -u; uname -a; python --version 2>&1; node --version 2>&1; npm --version 2>&1; git --version; } \
  2>&1 | tee "$OUT/01_env.txt" >> "$OUT/summary.txt"

sec "2. GIT STATE"
{
  git rev-parse --abbrev-ref HEAD
  git log --oneline -15
  echo "--- status"; git status -s
  echo "--- branches"; git branch -vv
  echo "--- tracked files that look like secrets"
  git ls-files | grep -Ei '(^|/)\.env($|\.)|\.pem$|id_rsa|credentials' | grep -Ei -v 'example|sample|template'
  echo "--- untracked debug files"
  git ls-files --others --exclude-standard | grep -Ei 'debug_|hybrid_results|\.log$'
} 2>&1 | tee "$OUT/02_git.txt" >> "$OUT/summary.txt"

sec "3. SIZE AND LAYOUT"
{
  echo "--- python files / LOC"
  find . -name '*.py' -not -path './.venv/*' -not -path './node_modules/*' -not -path './inspect_out/*' \
    | xargs wc -l 2>/dev/null | sort -n | tail -15
  echo "--- top-level dirs"; ls -1
  echo "--- web src files"; find web/src -type f 2>/dev/null | wc -l
  echo "--- sql files"; find . -name '*.sql' -not -path './node_modules/*' 2>/dev/null
} 2>&1 | tee "$OUT/03_layout.txt" >> "$OUT/summary.txt"

sec "4. ROUTES AND MCP SURFACE"
{
  grep -rnE '@(router|app)\.(get|post|put|delete|patch)\(' $EXC --include=*.py . | head -80
  echo "--- mcp tool names"
  grep -rnE 'TOOL_NAME|"name":\s*"' $EXC --include=*.py bintu 2>/dev/null | head -20
} 2>&1 | tee "$OUT/04_routes.txt" >> "$OUT/summary.txt"

sec "5. AUTH, RATE LIMITS, BILLING AND METERING"
{
  echo "--- auth"
  grep -rnEi 'X-API-Key|Authorization|Security\(|Depends\(.*auth|REQUIRE_AUTH' $EXC --include=*.py . | head -40
  echo "--- rate limiting"
  grep -rnEi 'ratelimit|rate_limit|slowapi|upstash' $EXC --include=*.py . | head -20
  echo "--- metering / billing"
  grep -rnEi 'metering|UsageEvent|queue_usage|record_usage|rapidapi|mcpize|stripe|paddle|polar|billable' $EXC --include=*.py --include=*.sql --include=*.ts --include=*.tsx . | mask | head -80
  echo "--- usage-write failure handling"
  grep -rnEi 'usage.*(warning|except|fail)' $EXC --include=*.py bintu 2>/dev/null | head -20
} 2>&1 | tee "$OUT/05_auth_billing.txt" >> "$OUT/summary.txt"

sec "6. SECURITY GREPS (values masked)"
{
  echo "--- risky calls"
  grep -rnE 'verify\s*=\s*False|shell\s*=\s*True|\beval\(|\bexec\(|pickle\.load|yaml\.load\(' $EXC --include=*.py . | grep -v test | head -20
  echo "--- SSRF guard"
  grep -rnEi 'is_private|is_loopback|getaddrinfo|follow_redirects|max_redirects' $EXC --include=*.py bintu 2>/dev/null | head -20
  echo "--- CORS"
  grep -rnE 'CORSMiddleware|allow_origins|allow_credentials' $EXC --include=*.py . | head -10
  echo "--- hard-coded secret-like strings"
  grep -rnEI '(api[_-]?key|secret|token|password)\s*[=:]\s*["'"'"'][A-Za-z0-9_\-]{16,}["'"'"']' $EXC . \
    | grep -Eiv 'example|sample|test|placeholder|changeme|your_' | mask | head -20
  echo "--- committed env files (names only)"
  git ls-files | grep -E '(^|/)\.env' | grep -v example
  echo "--- supabase service role use"
  grep -rnEi 'service_role|SUPABASE_SERVICE' $EXC --include=*.py . | mask | head -10
  echo "--- tables without RLS (names)"
  grep -rhoiE 'create table( if not exists)? (public\.)?[a-z_]+' $EXC --include=*.sql . | awk '{print tolower($NF)}' | sort -u > "$OUT/_tables.txt"
  grep -rhoiE 'alter table( only)? (public\.)?[a-z_]+ enable row level security' $EXC --include=*.sql . | awk '{print tolower($3)}' | sort -u > "$OUT/_rls.txt"
  sed 's/^public\.//' "$OUT/_tables.txt" | sort -u > "$OUT/_t.txt"; sed 's/^public\.//' "$OUT/_rls.txt" | sort -u > "$OUT/_r.txt"
  echo "no RLS statement:"; comm -23 "$OUT/_t.txt" "$OUT/_r.txt"
  rm -f "$OUT"/_*.txt
} 2>&1 | tee "$OUT/06_security.txt" >> "$OUT/summary.txt"

sec "7. CITATION AND EXPORT PATH"
{
  grep -rnEi 'citation_title|dc\.title|source_metadata|csl|bibtex|\.ris' $EXC --include=*.py --include=*.ts --include=*.tsx . | head -40
  echo "--- leftover '| PLOS One' style suffix handling"
  grep -rnEi 'PLOS One|site_name|strip.*suffix' $EXC --include=*.py --include=*.ts --include=*.tsx . | head -15
} 2>&1 | tee "$OUT/07_citations.txt" >> "$OUT/summary.txt"

sec "8. TODO / FIXME / DEBUG LEFTOVERS"
{
  grep -rnE 'TODO|FIXME|XXX|HACK' $EXC --include=*.py --include=*.ts --include=*.tsx . | head -40
  grep -rnE 'print\(|console\.log\(|breakpoint\(|pdb' $EXC --include=*.py --include=*.ts --include=*.tsx . | grep -v test | head -30
} 2>&1 | tee "$OUT/08_leftovers.txt" >> "$OUT/summary.txt"

sec "9. DEPENDENCIES"
{
  [ -f requirements.txt ] && { echo "unpinned:"; grep -vE '==|^#|^$|^-' requirements.txt; }
  command -v pip-audit >/dev/null && pip-audit -r requirements.txt 2>&1 | tail -25 || echo "pip-audit not installed (pip install pip-audit)"
  [ -f web/package.json ] && (cd web && npm audit --omit=dev 2>&1 | tail -20)
} 2>&1 | tee "$OUT/09_deps.txt" >> "$OUT/summary.txt"

if [ -f bintu_audit.py ] || [ -f bintuaudit.py ]; then
  sec "10. REPO AUDIT SCRIPT (static)"
  A=$( [ -f bintu_audit.py ] && echo bintu_audit.py || echo bintuaudit.py )
  python "$A" --repo . --out "$OUT/audit_static" 2>&1 | tail -60 | tee "$OUT/10_audit_static.txt" >> "$OUT/summary.txt"
  if [ -n "$LIVE" ]; then
    sec "11. LIVE AUDIT (read-only)"
    [ -z "${BINTUAPIKEY:-}" ] && echo "BINTUAPIKEY not set; authenticated checks will be skipped"
    python "$A" --repo . --skip-static --url "$LIVE" --out "$OUT/audit_live" 2>&1 | tail -60 \
      | tee "$OUT/11_audit_live.txt" >> "$OUT/summary.txt"
  fi
fi

if [ "$RUN_TESTS" = 1 ]; then
  sec "12. PYTHON TESTS"
  timeout 600 python -m pytest -q -x --maxfail=5 2>&1 | tail -40 | tee "$OUT/12_tests.txt" >> "$OUT/summary.txt"
fi

if [ "$RUN_WEB" = 1 ] && [ -d web ]; then
  sec "13. WEB VERIFY"
  (cd web && timeout 600 npm run verify 2>&1 | tail -40) | tee "$OUT/13_web.txt" >> "$OUT/summary.txt"
fi

echo; echo "Done. Share: $OUT/summary.txt  (full parts are in $OUT/)"
