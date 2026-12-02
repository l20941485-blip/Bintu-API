# Offline RAG evaluation

The evaluation uses 20 synthetic, checked-in documents and 60 annotated
questions. It never accesses the network, Supabase, model APIs, credentials, or
customer data.

Run the threshold gate and write its machine-readable report:

```powershell
python -m tests.rag.evaluations.rag_evaluation `
  --output tests/rag/evaluations/report.json `
  --check
pytest tests/rag/evaluations -q
```

The corpus and question labels describe evidence spans and source URLs
explicitly. Multi-hop and comparison cases measure whether keyword retrieval
returns the annotated evidence; they do not imply that the extractive answerer
performs generative reasoning. Ambiguous and unsupported cases require
abstention.

The report includes retrieval hit rate, complete evidence rate,
citation-selected precision@5, raw retrieval precision@5, evidence coverage,
citation accuracy and completeness, grounding, unsupported-answer rate,
refusal correctness, local latency, and a character-based token cost proxy.
The proxy is not a provider-token count or monetary cost. Latency is diagnostic
and intentionally has no regression threshold because it varies with the
local test environment. Configured quality thresholds fail the command when
`--check` is supplied.

The report compares citation accuracy with `baseline.json`, measured on this
same corpus before answer selection was narrowed to stronger evidence matches.
The evaluation requires at least a 10 percentage-point citation-accuracy
improvement over that recorded baseline.

The keyword adapter mirrors the current SQL baseline: case-insensitive query
term matches in chunk text or heading paths, filtered by document, owner, and
access labels, ordered by match score and chunk ID. Keep adapter and deployed
scoring semantics aligned when either changes.
