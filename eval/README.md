# eval/README.md

## Purpose

This directory provides a retrieval evaluation harness for the Bintu RAG knowledge core.
It ingests a small fixture corpus into a throwaway PostgreSQL + pgvector database and
scores pure-vector (keyword) retrieval and hybrid (keyword + embedding) retrieval
at several cutoffs. The harness records baseline metrics that gate future changes.

## How to run

```bash
# 1. Ensure PostgreSQL + pgvector is available:
#    - Docker:  docker run --name pgvect -e POSTGRES_PASSWORD=eval
#      -p 5432:5432 pgvector/pgvector:pg16
#    - Or install locally; the DSN below assumes `postgresql://eval:eval@localhost:5432/bintu_eval`

# 2. Install the Python dependencies in the repo's virtual environment:
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pip install fastembed psycopg2-binary pyyaml

# 3. Run the harness:
BINTU_EVAL_DATABASE_URL="postgresql://eval:eval@localhost:5432/bintu_eval" \
  python eval/run_eval.py

# Or pass the DSN directly:
python eval/run_eval.py --database-url "postgresql://eval:eval@localhost:5432/bintu_eval"
```

The harness will:

1. Apply the Supabase migrations + the compat shim if needed.
2. Ingest all 12 corpus documents through the production `ingest_bintu_rag_revision` RPC.
3. For each of the 40 questions in `eval/questions.yaml`, run retrieval at
   `k ∈ {1, 3, 5, 10}`:
   - **Vector**: pure keyword search via `search_authorized_rag_chunks`.
   - **Hybrid**: keyword + embedding rerank via `search_authorized_rag_chunks_hybrid`.
4. Compute recall@k, precision@k, and MRR per question type.
5. For no-answer questions, record the top-1 score so a decision threshold can be chosen later.
6. Print a Markdown table of aggregate results and write `eval/results/<timestamp>.json`.
7. Exit non-zero if `recall@5` for hybrid drops more than the configurable tolerance
   (default 5%) below `eval/baseline.json`.

## Adding questions

Edit `eval/questions.yaml`. Each question requires:

- `id` — unique string (use `qaNN` for no-answer questions).
- `type` — one of `keyword`, `semantic`, `multi-document`, `no-answer`.
- `question` — the natural-language query.
- `relevant` — only for non-`no-answer` types. A list of `{doc, substring}` pairs.
  The harness grades a hit when any returned chunk whose document is in `relevant`
  also contains the given `substring` (case-insensitive, whitespace-normalised).
  For `no-answer` questions, `relevant` must be an empty list `[]`.

### Adding no-answer questions

No-answer questions model queries where nothing relevant exists in the corpus.
They carry `relevant: []` and the harness records their `top1_score` so you can
pick a threshold above which answers are accepted.

Example:
```yaml
  - id: qa01
    type: no-answer
    question: "What is the melting point of the Kestrel Point lighthouse lens glass?"
    relevant: []
```

## Adding corpus documents

Place new `.md` files in `eval/corpus/`. The harness auto-detects `.md` files;
each file's stem becomes its document id. Documents are ingested through the
production ingestion RPC, so chunk boundaries and metadata mirror production.

## How to read the report

The harness prints a Markdown table with recall@k for vector vs hybrid at each k,
per-question-type breakdowns, and no-answer top-1 scores. It also lists any
questions where hybrid retrieval underperforms vector retrieval (per-k) so you can
spot regressions. The JSON result at `eval/results/<timestamp>.json` contains the
full per-question data, aggregate metrics, and timestamps for reproducibility.

## Baseline and gate

The first run produces `eval/baseline.json`. Subsequent runs compare their hybrid
recall@5 against this baseline; the process exits non-zero if recall@5 drops more
than `BINTU_EVAL_TOLERANCE` (default 0.05 = 5 percentage points) below the
baseline value. Use `--update-baseline` to overwrite the baseline when a change
is intentional.

Example:

```bash
# Run and overwrite baseline:
BINTU_EVAL_DATABASE_URL="postgresql://eval:eval@localhost:5432/bintu_eval" \
  python eval/run_eval.py --update-baseline

# Run against existing baseline (fails if recall@5 drops >5pp):
BINTU_EVAL_DATABASE_URL="postgresql://eval:eval@localhost:5432/bintu_eval" \
  python eval/run_eval.py
```

## CI

A GitHub Actions workflow (`.github/workflows/retrieval-eval.yml`) runs the harness
against a `pgvector/pgvector:pg16` service container on every push/PR to `main`,
triggered by changes to `bintu/rag/**`, `supabase/migrations/**`, or `eval/**`.
The workflow uploads results as an artifact for downstream review.