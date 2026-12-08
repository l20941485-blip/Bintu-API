import type { Source, SourceChunk } from '../types/source';
import { apiRequest } from './client';

interface BackendDocument {
  document_id: string;
  canonical_url: string;
  title?: string | null;
  source_type: string;
  created_at: string;
  updated_at: string;
  revision_count: number;
}

interface BackendDocumentList {
  documents: BackendDocument[];
  total: number;
  limit: number;
  offset: number;
}

interface BackendChunkPreview {
  chunk_id: string;
  chunk_index: number;
  heading_path?: string[];
  preview: string;
}

interface BackendDocumentDetail {
  document: BackendDocument;
  revision: {
    revision_id: string;
    source_url: string;
    final_url?: string | null;
    extracted_at: string;
    status: string;
  };
  chunk_count: number;
  chunks: BackendChunkPreview[];
}

interface BackendIngestResponse {
  document_id: string;
  revision_id: string;
  chunk_count: number;
  chunks: Array<{
    chunk_id: string;
    chunk_index: number;
    chunk_sha256: string;
  }>;
}

function getDomain(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

function toDateOnly(value: string): string {
  return value.slice(0, 10);
}

function toSource(document: BackendDocument): Source {
  const url = document.canonical_url;

  return {
    id: document.document_id,
    title: document.title || getDomain(url),
    url,
    domain: getDomain(url),
    status: 'Ready',
    addedDate: toDateOnly(document.created_at),
    documentId: document.document_id,
    chunkCount: document.revision_count,
    summary: '',
  };
}

export async function fetchSources(): Promise<Source[]> {
  const result = await apiRequest<BackendDocumentList>(
    '/api/v1/mobile/rag/documents?limit=100&offset=0'
  );

  return result.documents.map(toSource);
}

export async function addSource(url: string): Promise<Source> {
  const result = await apiRequest<BackendIngestResponse>(
    '/api/v1/mobile/rag/ingest',
    {
      method: 'POST',
      body: JSON.stringify({
        url,
        max_tokens: 1000,
        overlap_tokens: 0,
      }),
    }
  );

  return {
    id: result.document_id,
    title: getDomain(url),
    url,
    domain: getDomain(url),
    status: 'Ready',
    addedDate: new Date().toISOString().slice(0, 10),
    documentId: result.document_id,
    chunkCount: result.chunk_count,
    summary: '',
  };
}

export async function deleteSource(sourceId: string): Promise<void> {
  await apiRequest<{ document_id: string; deleted: boolean }>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}`,
    {
      method: 'DELETE',
    }
  );
}

export async function refreshSource(sourceId: string): Promise<Source> {
  const result = await apiRequest<BackendIngestResponse>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}/refresh`,
    {
      method: 'POST',
      body: JSON.stringify({
        max_tokens: 1000,
        overlap_tokens: 0,
      }),
    }
  );

  const detail = await fetchSourceById(sourceId);

  return {
    ...(detail ?? {
      id: sourceId,
      title: '',
      url: '',
      domain: '',
      status: 'Ready' as const,
      addedDate: new Date().toISOString().slice(0, 10),
      documentId: sourceId,
      chunkCount: 0,
      summary: '',
    }),
    status: 'Ready',
    chunkCount: result.chunk_count,
  };
}

export async function fetchSourceChunks(
  sourceId: string
): Promise<SourceChunk[]> {
  const detail = await apiRequest<BackendDocumentDetail>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}`
  );

  return detail.chunks.map((chunk) => ({
    index: chunk.chunk_index,
    headingPath: (chunk.heading_path ?? []).join(' > '),
    excerpt: chunk.preview,
    tokenCount: Math.ceil(chunk.preview.length / 4),
  }));
}

export async function fetchSourceById(
  sourceId: string
): Promise<Source | null> {
  try {
    const detail = await apiRequest<BackendDocumentDetail>(
      `/api/v1/mobile/rag/documents/${encodeURIComponent(sourceId)}`
    );

    return toSource(detail.document);
  } catch (error) {
    if (error instanceof Error && 'status' in error && error.status === 404) {
      return null;
    }

    throw error;
  }
}

export type IngestSourceResponse = {
  document_id: string;
  revision_id: string;
  chunk_count: number;
  chunks: unknown[];
};

export type KnowledgeDocument = {
  id: string;
  title?: string;
  url?: string;
  created_at?: string;
  [key: string]: unknown;
};

export type ListSourcesResponse = {
  documents: KnowledgeDocument[];
  total: number;
  limit: number;
  offset: number;
};

export type AskKnowledgeResponse = {
  answer: string;
  insufficient_evidence: boolean;
  abstention_reason: string | null;
  citations: unknown[];
};

export async function ingestSource(url: string): Promise<IngestSourceResponse> {
  return apiRequest<IngestSourceResponse>("/api/v1/mobile/rag/ingest", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}

export async function listSources(
  limit = 20,
  offset = 0,
): Promise<ListSourcesResponse> {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  return apiRequest<ListSourcesResponse>(
    `/api/v1/mobile/rag/documents?${query.toString()}`,
  );
}

export async function askKnowledgeBase(
  query: string,
): Promise<AskKnowledgeResponse> {
  return apiRequest<AskKnowledgeResponse>("/api/v1/mobile/rag/answers", {
    method: "POST",
    body: JSON.stringify({ query }),
  });
}
