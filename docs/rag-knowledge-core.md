# RAG knowledge core

## Purpose

The RAG knowledge core stores canonical extracted web content as retrieval-ready chunks with stable identity, provenance, and access metadata.

## Data model

- `Document`: canonical source identity.
- `DocumentRevision`: immutable extracted-content version.
- `Chunk`: retrieval-ready unit derived from one revision.

## Identity

- Documents are identified by normalized canonical URL and source type.
- Revisions are identified by document, content hash, and extraction configuration.
- Chunks reuse the existing deterministic chunk ID scheme.
- `chunk_sha256` identifies exact chunk text.
- `content_sha256` identifies canonical revision content.

## Access model

The system supports public knowledge and user-owned documents. User-owned
documents are scoped by the authenticated owner identity in the repository
query; callers cannot select a different owner. `access_labels` provide
retrieval-time authorization metadata.

### Retrieval authorization

`access_labels` are retrieval scopes, not deny rules.

- Omitting `access_labels`, or sending an empty array, searches all knowledge available to the caller under the owner and document filters.
- Supplying one or more labels restricts retrieval to chunks whose stored `access_labels` overlap the requested labels.
- Owner authorization is independent: public documents are available to authorized callers, while user-owned documents are available only to their owner.
- The `docs` label identifies the shared documentation collection; it does not itself grant or deny access.

## Storage

Postgres is the canonical store for documents, revisions, chunks, metadata, and retrieval indexes. Chunk text remains in Postgres for the initial implementation.

## Retrieval and evaluation

Keyword retrieval is the current baseline. The offline evaluation in
`tests/rag/evaluations/` uses an annotated synthetic corpus, measures retrieval
and citation quality, and gates regressions without network access or model
calls. Answers are extractive, cite retrieved evidence, and abstain when the
evidence threshold is not met.

## Non-goals

This milestone does not add embeddings, vector databases, rerankers,
LLM-generated answers, or autonomous agent orchestration. Consider future
retrieval strategies only after measured evaluation demonstrates the baseline
weakness and a candidate improves it.
