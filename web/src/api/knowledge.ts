import { apiRequest } from "./client";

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

export async function deleteSource(documentId: string): Promise<void> {
  await apiRequest<void>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(documentId)}`,
    { method: "DELETE" },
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

export async function refreshSource(documentId: string): Promise<unknown> {
  return apiRequest<unknown>(
    `/api/v1/mobile/rag/documents/${encodeURIComponent(documentId)}/refresh`,
    { method: "POST" },
  );
}
