#!/usr/bin/env bash
# inspect_billing.sh - read-only. Output: ./inspect_out/billing/
set -u
OUT="inspect_out/billing"; rm -rf "$OUT"; mkdir -p "$OUT"
mask() { sed -E \
  -e 's/(eyJ[A-Za-z0-9_-]{6})[A-Za-z0-9_.-]{10,}/\1****/g' \
  -e 's/(sk_|pk_|whsec_|rk_)[A-Za-z0-9_]{6,}/\1****/g' \
  -e 's/((api[_-]?key|secret|token|password)[A-Za-z_]*[ ]*[=:][ ]*["'"'"'])[^"'"'"']{6,}/\1****/Ig'; }
say() { printf '\n===== %s =====\n' "$1"; }

{
say "1. BILLING FILES (masked)"
for f in bintu/billing/service.py bintu/billing/models.py bintu/billing/supabase.py \
         bintu/metering/billing.py bintu/metering/service.py bintu/metering/models.py \
         bintu/metering/supabase.py bintu/middleware/usage.py; do
  if [ -f "$f" ]; then
    printf '\n----- %s (%s lines) -----\n' "$f" "$(wc -l < "$f")"
    mask < "$f"
  else
    echo "MISSING: $f"
  fi
done

say "2. WHO IMPORTS EACH BILLING MODULE (overlap check)"
grep -rnE 'from bintu\.(billing|metering)|import bintu\.(billing|metering)' bintu tests main.py 2>/dev/null \
  | grep -v '^tests/' | sort

say "3. DUPLICATE SYMBOLS BETWEEN billing/ AND metering/"
for d in bintu/billing bintu/metering; do
  grep -hoE '^(async )?(def|class) [A-Za-z_0-9]+' $d/*.py 2>/dev/null \
    | awk '{print $NF}' | sort -u > "$OUT/_$(basename $d).syms"
done
echo "names defined in both:"; comm -12 "$OUT/_billing.syms" "$OUT/_metering.syms"

say "4. METERING RESILIENCE TEST ACROSS BRANCHES"
git for-each-ref --format='%(refname:short)' refs/heads | while read -r b; do
  if git cat-file -e "$b:tests/unit/test_metering_resilience.py" 2>/dev/null; then
    echo "present on: $b"
  fi
done
echo "--- history in any branch"
git log --all --oneline --follow -- tests/unit/test_metering_resilience.py 2>/dev/null | head -10
echo "--- other tests mentioning usage failure / redaction"
grep -rlEi 'supabase unavailable|malformed|credential|redact' tests | grep -Ei 'meter|usage|billing'

say "5. FAIL-OPEN AND ZERO-TOKEN HANDLING"
grep -nEi 'except|logger\.(warning|exception|error)|tokens?\s*=\s*0|int\(|ValueError' \
  bintu/middleware/usage.py bintu/metering/*.py bintu/billing/*.py 2>/dev/null | mask

say "6. WHICH REQUESTS ARE BILLABLE / METERED"
grep -nEi 'billable|NON_BILLABLE|method|GET|OPTIONS|X-RapidAPI|mcpize|proxy_secret|identity' \
  bintu/middleware/usage.py bintu/metering/service.py 2>/dev/null | mask | head -60

say "7. IDEMPOTENCY / DUPLICATE-EVENT PROTECTION"
grep -rnEi 'idempot|dedup|request_id|event_id|unique|on conflict' \
  bintu/billing bintu/metering bintu/middleware migrations supabase 2>/dev/null | head -30

say "8. TITLE-METADATA TESTS (citation_title / dc.title)"
grep -rnEi 'citation_title|dc\.title|og:title' tests bintu 2>/dev/null | mask | head -30
echo "--- fixtures that look like PLOS or journal pages"
grep -rliE 'plos|citation_author' tests/fixtures 2>/dev/null

say "9. DUPLICATE TEST FILE NAMES"
find tests -name 'test_*.py' -printf '%f\n' 2>/dev/null | sort | uniq -d | while read -r n; do
  echo "$n"; find tests -name "$n"
  files=$(find tests -name "$n")
  if [ "$(echo "$files" | xargs md5sum | awk '{print $1}' | sort -u | wc -l)" = 1 ]; then
    echo "  -> IDENTICAL copies"; else echo "  -> differ"; fi
done

say "10. FOCUSED TEST RUN"
timeout 300 python -m pytest -q tests/billing tests/unit/test_usage_billing_policy.py \
  tests/unit/test_usage_billing_response.py tests/unit/test_quality_policy_metering.py 2>&1 | tail -25
} > "$OUT/report.txt" 2>&1

rm -f "$OUT"/_*.syms
echo "Wrote $OUT/report.txt ($(wc -l < "$OUT/report.txt") lines)"
echo "Skim it for leftover secrets before sharing."