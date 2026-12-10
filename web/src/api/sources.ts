import { z } from 'zod';
import {
  backendAnswerResponseSchema,
  type BackendAnswerResponsePayload,
  mapAnswerResponseToResult,
  parseAnswerResponse,
} from './answers';
import type {
  CacheLayer,
  LimitingFactor,
  Source,
  SourceChunk,
  SourceIngestOptions,
  SourceStatus,
} from '../types/source';
import { apiRequest } from './client';

const cacheLayerSchema = z.enum(['none', 'memory', 'persistent']);
const limitingFactorSchema = z.enum(['none', 'char_cap', 'token_budget']);
const chunkStrategySchema = z.enum(['semantic', 'sequential']);
const summaryModeSchema = z.enum(['none', 'leading', 'key_sentences']);

const backendDocumentSchema = z
  .object({
    id: z.string().optional(),
    document_id: z.string().optional(),
    canonical_url: z.string().optional(),
    url: z.string().optional(),
    final_url: z.string().nullable().optional(),
    title: z.string().nullable().optional(),
    source_type: z.string().optional(),
    status: z.string().optional(),
    summary: z.string().nullable().optional(),
    chunk_count: z.number().int().nonnegative().optional(),
    revision_count: z.number().int().nonnegative().optional(),
    approx_tokens: z.number().int().nonnegative().optional(),
    html_tokens: z.number().int().nonnegative().optional(),
    tokens_saved_estimate: z.number().int().nonnegative().optional(),
    cache_hit: z.boolean().optional(),
    cache_layer: cacheLayerSchema.optional(),
    revalidated: z.boolean().optional(),
    truncated: z.boolean().optional(),
    limiting_factor: limitingFactorSchema.optional(),
    created_at: z.string().optional(),
    updated_at: z.string().optional(),
  })
  .passthrough();

const backendDocumentListSchema = z.object({
  documents: z.array(backendDocumentSchema),
  total: z.number().int().nonnegative(),
  limit: z.number().int().nonnegative(),
  offset: z.number().int().nonnegative(),
});

const backendChunkPreviewSchema = z
  .object({
    chunk_id: z.string(),
    chunk_index: z.number().int().nonnegative(),
    heading_path: z.array(z.string()).optional(),
    preview: z.string(),
    approx_tokens: z.number().int().nonnegative().optional(),
    token_count: z.number().int().nonnegative().optional(),
    char_start: z.number().int().nullable().optional(),
    char_end: z.number().int().nullable().optional(),
    contains_code: z.boolean().optional(),
    contains_table: z.boolean().optional(),
    contains_links: z.boolean().optional(),
    link_count: z.number().int().nonnegative().optional(),
  })
  .passthrough();

const backendDocumentDetailSchema = z.object({
  document: backendDocumentSchema,
  revision: z
    .object({
      revision_id: z.string().optional(),
      source_url: z.string().optional(),
      final_url: z.string().nullable().optional(),
      extracted_at: z.string().optional(),
      status: z.string().optional(),
      approx_tokens: z.number().int().nonnegative().optional(),
      html_tokens: z.number().int().nonnegative().optional(),
      tokens_saved_estimate: z.number().int().nonnegative().optional(),
      cache_hit: z.boolean().optional(),
      cache_layer: cacheLayerSchema.optional(),
      revalidated: z.boolean().optional(),
      truncated: z.boolean().optional(),
      limiting_factor: limitingFactorSchema.optional(),
    })
    .passthrough()
    .optional(),
  chunk_count: z.number().int().nonnegative().optional(),
  chunks: z.array(backendChunkPreviewSchema).optional(),
});

const backendIngestResponseSchema = z
  .object({
    document_id: z.string(),
    revision_id: z.string(),
    chunk_count: z.number().int().nonnegative(),
    chunks: z
      .array(
        z
          .object({
            chunk_id: z.string().optional(),
            chunk_index: z.number().int().nonnegative().optional(),
            chunk_sha256: z.string().optional(),
          })
          .passthrough()
      )
      .optional(),
  })
  .passthrough();

const backendDeleteResponseSchema = z
  .object({
    document_id: z.string().optional(),
    deleted: z.boolean().optional(),
  })
  .passthrough();

export const askKnowledgeResponseSchema = backendAnswerResponseSchema;

export type BackendDocument = z.infer<typeof backendDocumentSchema>;
export type IngestSourceResponse = z.infer<typeof backendIngestResponseSchema>;
export type KnowledgeDocument = BackendDocument;
export type ListSourcesResponse = z.infer<typeof backendDocumentListSchema>;
export type AskKnowledgeResponse = BackendAnswerResponsePayload;

function parseWithSchema<T>(schema: z.ZodType<T>, payload: unknown, label: string): T {
  const parsed = schema.safeParse(payload);
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    const path = issue?.path?.length ? issue.path.join('.') : 'root';
    throw new Error(`Invalid ${label} response at ${path}: ${issue?.message ?? 'schema mismatch'}`);
  }
  return parsed.data;
}

function getDomain(url: string): string {
  if (!url) {
    return 'local';
  }
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

function toDateOnly(value: string | undefined): string {
  if (!value) {
    return new Date().toISOString().slice(0, 10);
  }
  return value.slice(0, 10);
}

function normalizeSourceStatus(rawStatus: string | undefined): SourceStatus {
  if (!rawStatus) {
    return 'Ready';
  }
  const lower = rawStatus.toLowerCase();
  if (lower === 'processing' || lower === 'pending') {
    return 'Processing';
  }
  if (lower === 'failed' || lower === 'error') {
    return 'Failed';
  }
  return 'Ready';
}

function buildIngestPayload(
  options?: SourceIngestOptions,
  extra: Record<string, unknown> = {}
): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    max_tokens: options?.max_tokens ?? 1000,
    overlap_tokens: options?.overlap_tokens ?? 0,
    ...extra,
  };

  if (options?.chunk_strategy !== undefined) {
    payload.chunk_strategy = chunkStrategySchema.parse(options.chunk_strategy);
  }
  if (options?.summary_mode !== undefined) {
    payload.summary_mode = summaryModeSchema.parse(options.summary_mode);
  }
  if (options?.summary_sentence_count !== undefined) {
    payload.summary_sentence_count = options.summary_sentence_count;
  }

  return payload;
}

export function toSource(document: BackendDocument): Source {
  const id = document.document_id ?? document.id ?? '';
  const url = document.canonical_url ?? document.url ?? '';
  const domain = getDomain(url);
  const title =
    document.title && document.title.trim()
      ? document.title.trim()
      : url
        ? domain
        : 'Untitled source';
  const chunkCount =
    typeof document.chunk_count === 'number'
      ? document.chunk_count
      : typeof document.revision_count === 'number'
        ? document.revision_count
        : 0;

  return {
    id,
    title,
    url,
    domain,
    status: normalizeSourceStatus(document.status),
    addedDate: toDateOnly(document.created_at ?? document.updated_at),
    documentId: id || null,
    chunkCount,
    summary: document.summary ?? '',
    finalUrl: document.final_url ?? null,
    approxTokens: document.approx_tokens,
    htmlTokens: document.html_tokens,
    tokensSavedEstimate: document.tokens_saved_estimate,
    cacheHit: document.cache_hit,
    cacheLayer: document.cache_layer as CacheLayer | undefined,
    revalidated: document.revalidated,
    truncated: document.truncated,
    limitingFactor: document.limiting_factor as LimitingFactor | undefined,
  };
}

export async function listSources(
  limit = 100,
  offset = 0
): Promise<ListSourcesResponse> {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  const raw = await apiRequest<unknown>(
    `/api/v1/mobile/rag/documents?${query.toString()}`
  );

  return parseWithSchema(backendDocumentListSchema, raw, 'document list');
}

export async function fetchSources(): Promise<Source[]> {
  const result = await listSources(100, 0);
  return result.documents.map(toSource);
}

export async function ingestSource(
  url: string,
  options?: SourceIngestOptions
): Promise<IngestSourceResponse> {
  const raw = await apiRequest<unknown>('/api/v1/mobile/rag/ingest', {
    method: 'POST',
    body: JSON.stringify(buildIngestPayload(options, { url })),
  });

  return parseWithSchema(backendIngestResponseSchema, raw, 'ingest');
}

export async function addSource(
  url: string,
  options?: SourceIngestOptions
): Promise<Source> {
  const result = await ingestSource(url, options);
  const domain = getDomain(url);

  return {
    id: result.document_id,
    title: domain,
    url,
    domain,
    status: 'Ready',
    addedDate: new Date().toISOString().slice(0, 10),
    documentId: result.document_id,
    chunkCount: result.chunk_count,
    summary: '',
  };
}

export async function deleteSource(sourceId: string): Promise<void> {
  const raw = await apiRequest<unknown>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}`,
    {
      method: 'DELETE',
    }
  );
  parseWithSchema(backendDeleteResponseSchema, raw, 'delete source');
}

export async function refreshSource(
  sourceId: string,
  options?: SourceIngestOptions
): Promise<Source> {
  const raw = await apiRequest<unknown>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}/refresh`,
    {
      method: 'POST',
      body: JSON.stringify(buildIngestPayload(options)),
    }
  );
  parseWithSchema(backendIngestResponseSchema, raw, 'refresh source');
  const detail = await fetchSourceById(sourceId);

  return {
    ...(detail ?? {
      id: sourceId,
      title: 'Untitled source',
      url: '',
      domain: 'local',
      status: 'Ready' as const,
      addedDate: new Date().toISOString().slice(0, 10),
      documentId: sourceId,
      chunkCount: 0,
      summary: '',
    }),
  };
}

export async function fetchSourceChunks(
  sourceId: string
): Promise<SourceChunk[]> {
  const raw = await apiRequest<unknown>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}`
  );
  const detail = parseWithSchema(backendDocumentDetailSchema, raw, 'source detail');

  return (detail.chunks ?? []).map((chunk) => ({
    index: chunk.chunk_index,
    headingPath: (chunk.heading_path ?? []).join(' > '),
    excerpt: chunk.preview,
    tokenCount:
      chunk.approx_tokens ??
      chunk.token_count ??
      Math.ceil(chunk.preview.length / 4),
    charStart: chunk.char_start ?? null,
    charEnd: chunk.char_end ?? null,
    containsCode: chunk.contains_code,
    containsTable: chunk.contains_table,
    containsLinks: chunk.contains_links,
    linkCount: chunk.link_count,
  }));
}

export async function fetchSourceById(
  sourceId: string
): Promise<Source | null> {
  try {
    const raw = await apiRequest<unknown>(
      `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}`
    );
    const detail = parseWithSchema(backendDocumentDetailSchema, raw, 'source detail');
    return toSource(detail.document);
  } catch (error) {
    if (error instanceof Error && 'status' in error && error.status === 404) {
      return null;
    }

    throw error;
  }
}

export async function askKnowledgeBase(
  query: string
): Promise<AskKnowledgeResponse> {
  const raw = await apiRequest<unknown>('/api/v1/mobile/rag/answers', {
    method: 'POST',
    body: JSON.stringify({ query }),
  });

  return parseWithSchema(askKnowledgeResponseSchema, raw, 'knowledge answer');
}
