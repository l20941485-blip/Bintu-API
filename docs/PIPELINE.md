# Bintu research release: pipeline and scope

## Stages
1. FETCH: robots, URL safety. Out: raw HTML, final_url, etag, retrieved_at.
2. EXTRACT: main content, drop terminal sections, keep tables and code. Out: clean text, content_hash.
3. SNAPSHOT: snapshot_id = hash(url + content_hash + PIPELINE_VERSION). Text stored once per snapshot.
4. CHUNK: semantic chunks with chunk_id, heading_path, section_index, table/code flags, char_start/char_end relative to the snapshot.
5. INDEX: embeddings, keyword index, full chunk metadata.
6. RETRIEVE: hybrid score with heading, entity and number boosts.
7. ANSWER: prose, constrained by query type; abstain on weak evidence.
8. CITE: minimal span; verify normalize(text[start:end]) == normalize(quote).
9. EXPORT: BibTeX, RIS, CSL-JSON, neighbours, JSONL/CSV.

## Contracts
- Offsets refer to the stored snapshot text.
- Chunks in a snapshot are contiguous and non-overlapping, or the overlap is documented.
- Every response carries snapshot_id, PIPELINE_VERSION and retrieved_at.
- Every cited claim has a quote that passes the verify check.

## In scope
Snapshots, verify and neighbours endpoints, citation export, bulk ingest and export, hybrid ranking,
answer rules, summarizer fixes, audit log, org data export and delete, academic plan (manual),
DPA, security overview, subprocessors, VPAT, HECVAT Lite.

## Out of scope
SOC 2, SSO, payment checkout, render_js, crawl, PDF, corpus-wide ask.

## Release gate
Citation integrity 100% on the eval suite; eval pass bars met; Zotero import works;
snapshot migration tested on a copy of production data; legal documents reviewed.
