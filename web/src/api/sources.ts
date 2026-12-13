import { z } from 'zod';
import { backendAnswerResponseSchema, type BackendAnswerResponsePayload } from './answers';
import type { components } from '../generated/openapi';
import type { Source, SourceChunk, SourceIngestOptions, SourceStatus } from '../types/source';
import { ApiError, apiRequest } from './client';

type Schemas = components['schemas'];
type Check<T extends U, U> = T;

const RAG_BASE = '/api/v1/mobile/rag';
const PAGE_SIZE = 100;

const backendDocumentSchema = z.object({
  document_id: z.string(),
  canonical_url: z.string(),
  title: z.string().nullable().optional(),
  source_type: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  revision_count: z.number().int().nonnegative(),
});

const backendDocumentMetadataSchema = backendDocumentSchema.omit({ revision_count: true });

const backendDocumentListSchema = z.object({
  documents: z.array(backendDocumentSchema),
  total: z.number().int().nonnegative(),
  limit: z.number().int().nonnegative(),
  offset: z.number().int().nonnegative(),
});

const backendChunkPreviewSchema = z.object({
  chunk_id: z.string(),
  chunk_index: z.number().int().nonnegative(),
  heading_path: z.array(z.string()).optional(),
  preview: z.string(),
});

const backendRevisionSchema = z.object({
  revision_id: z.string(),
  source_url: z.string(),
  final_url: z.string().nullable().optional(),
  extracted_at: z.string(),
  status: z.string(),
});

const backendDocumentDetailSchema = z.object({
  document: backendDocumentMetadataSchema,
  revision: backendRevisionSchema,
  chunk_count: z.number().int().nonnegative(),
  chunks: z.array(backendChunkPreviewSchema),
});

const backendIngestResponseSchema = z.object({
  document_id: z.string(),
  revision_id: z.string(),
  chunk_count: z.number().int().nonnegative(),
  chunks: z.array(
    z.object({
      chunk_id: z.string(),
      chunk_index: z.number().int().nonnegative(),
      chunk_sha256: z.string(),
    })
  ),
});

const backendDeleteResponseSchema = z.object({
  document_id: z.string(),
  deleted: z.boolean(),
});

export const askKnowledgeResponseSchema = backendAnswerResponseSchema;

export type BackendDocument = z.infer<typeof backendDocumentSchema>;
export type BackendDocumentDetail = z.infer<typeof backendDocumentDetailSchema>;
export type IngestSourceResponse = z.infer<typeof backendIngestResponseSchema>;
export type KnowledgeDocument = BackendDocument;
export type ListSourcesResponse = z.infer<typeof backendDocumentListSchema>;
export type AskKnowledgeResponse = BackendAnswerResponsePayload;

/** Compile-time contract check: a backend change that breaks these fails `tsc`. */
export type ContractChecks = [
  Check<Schemas['MobileRagDocument'], BackendDocument>,
  Check<Schemas['MobileRagDocumentDetailResponse'], BackendDocumentDetail>,
  Check<Schemas['MobileRagDocumentsResponse'], ListSourcesResponse>,
  Check<Schemas['MobileRagIngestResponse'], IngestSourceResponse>,
];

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
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

function normalizeSourceStatus(rawStatus: string): SourceStatus {
  const lower = rawStatus.toLowerCase();
  if (lower === 'processing' || lower === 'pending') return 'Processing';
  if (lower === 'failed' || lower === 'error') return 'Failed';
  return 'Ready';
}

function buildIngestPayload(
  options?: SourceIngestOptions,
  extra: Record<string, unknown> = {}
): Record<string, unknown> {
  return {
    max_tokens: options?.max_tokens ?? 1000,
    overlap_tokens: options?.overlap_tokens ?? 0,
    ...extra,
  };
}

export function toSource(document: BackendDocument): Source {
  const domain = getDomain(document.canonical_url);
  return {
    id: document.document_id,
    documentId: document.document_id,
    title: document.title?.trim() || domain,
    url: document.canonical_url,
    domain,
    status: 'Ready',
    addedDate: document.created_at.slice(0, 10),
    updatedDate: document.updated_at.slice(0, 10),
    chunkCount: null,
    revisionCount: document.revision_count,
    finalUrl: null,
  };
}

function toSourceFromDetail(detail: BackendDocumentDetail): Source {
  const { document, revision } = detail;
  const domain = getDomain(document.canonical_url);
  return {
    id: document.document_id,
    documentId: document.document_id,
    title: document.title?.trim() || domain,
    url: document.canonical_url,
    domain,
    status: normalizeSourceStatus(revision.status),
    addedDate: document.created_at.slice(0, 10),
    updatedDate: document.updated_at.slice(0, 10),
    chunkCount: detail.chunk_count,
    revisionCount: null,
    finalUrl: revision.final_url ?? null,
  };
}

export async function listSources(limit = PAGE_SIZE, offset = 0): Promise<ListSourcesResponse> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  const raw = await apiRequest<unknown>(`${RAG_BASE}/documents?${query.toString()}`);
  return parseWithSchema(backendDocumentListSchema, raw, 'document list');
}

export async function fetchSources(): Promise<Source[]> {
  const sources: Source[] = [];
  let offset = 0;
  for (;;) {
    const page = await listSources(PAGE_SIZE, offset);
    sources.push(...page.documents.map(toSource));
    offset += page.documents.length;
    if (page.documents.length === 0 || offset >= page.total) break;
  }
  return sources;
}

export async function ingestSource(
  url: string,
  options?: SourceIngestOptions
): Promise<IngestSourceResponse> {
  const raw = await apiRequest<unknown>(`${RAG_BASE}/ingest`, {
    method: 'POST',
    body: JSON.stringify(buildIngestPayload(options, { url })),
  });
  return parseWithSchema(backendIngestResponseSchema, raw, 'ingest');
}

export async function deleteSource(sourceId: string): Promise<void> {
  const raw = await apiRequest<unknown>(
    `${RAG_BASE}/documents/${encodeURIComponent(sourceId)}`,
    { method: 'DELETE' }
  );
  const result = parseWithSchema(backendDeleteResponseSchema, raw, 'delete source');
  if (!result.deleted) {
    throw new Error('The source was not deleted.');
  }
}

async function fetchDocumentDetail(sourceId: string): Promise<BackendDocumentDetail> {
  const raw = await apiRequest<unknown>(
    `${RAG_BASE}/documents/${encodeURIComponent(sourceId)}`
  );
  return parseWithSchema(backendDocumentDetailSchema, raw, 'source detail');
}

export async function fetchSourceById(sourceId: string): Promise<Source | null> {
  try {
    return toSourceFromDetail(await fetchDocumentDetail(sourceId));
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export async function fetchSourceChunks(sourceId: string): Promise<SourceChunk[]> {
  const detail = await fetchDocumentDetail(sourceId);
  return detail.chunks.map((chunk) => ({
    chunkId: chunk.chunk_id,
    index: chunk.chunk_index,
    headingPath: (chunk.heading_path ?? []).join(' > '),
    excerpt: chunk.preview,
  }));
}

export async function refreshSource(
  sourceId: string,
  options?: SourceIngestOptions
): Promise<Source> {
  await apiRequest<unknown>(
    `${RAG_BASE}/documents/${encodeURIComponent(sourceId)}/refresh`,
    { method: 'POST', body: JSON.stringify(buildIngestPayload(options)) }
  );
  const source = await fetchSourceById(sourceId);
  if (!source) {
    throw new Error('Source not found after refresh.');
  }
  return source;
}

export async function askKnowledgeBase(
  query: string,
  options: { documentId?: string; limit?: number } = {}
): Promise<AskKnowledgeResponse> {
  const body: Record<string, unknown> = { query };
  if (options.documentId) body.document_id = options.documentId;
  if (options.limit) body.limit = options.limit;

  const raw = await apiRequest<unknown>(`${RAG_BASE}/answers`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
  return parseWithSchema(askKnowledgeResponseSchema, raw, 'knowledge answer');
}

const backendUploadResponseSchema = backendIngestResponseSchema.extend({
  filename: z.string(),
  format: z.string(),
  byte_count: z.number().int().nonnegative(),
  sha256: z.string(),
  page_count: z.number().int().nullable().optional(),
  sheet_count: z.number().int().nullable().optional(),
  truncated: z.boolean(),
});

export type UploadSourceResponse = z.infer<typeof backendUploadResponseSchema>;
export type UploadContractCheck = Check<Schemas['RagUploadResponse'], UploadSourceResponse>;

export const UPLOAD_ACCEPT = '.pdf,.docx,.xlsx,.md,.markdown,.txt,.csv';

const UPLOAD_ERROR_MESSAGES: Record<number, string> = {
  413: 'This file is too large to upload.',
  415: 'This file type is not supported. Use PDF, DOCX, XLSX, Markdown, text or CSV.',
  422: 'No readable text was found in this file. Scanned PDFs are not supported yet.',
  429: 'Too many uploads. Wait a moment and try again.',
};

export function describeUploadError(error: unknown): string {
  if (error instanceof ApiError) {
    return UPLOAD_ERROR_MESSAGES[error.status] ?? error.message;
  }
  return error instanceof Error ? error.message : 'Upload failed.';
}

export async function uploadSource(
  file: File,
  options: { title?: string; collectionId?: string } = {}
): Promise<UploadSourceResponse> {
  const form = new FormData();
  form.append('file', file);
  if (options.title?.trim()) form.append('title', options.title.trim());
  if (options.collectionId) form.append('collection_id', options.collectionId);

  const raw = await apiRequest<unknown>('/api/v1/rag/documents/upload', {
    method: 'POST',
    body: form,
  });
  return parseWithSchema(backendUploadResponseSchema, raw, 'upload');
}
