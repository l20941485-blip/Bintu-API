export type SourceStatus = 'Ready' | 'Processing' | 'Failed';

export type ChunkStrategy = 'semantic' | 'sequential';

export type SummaryMode = 'none' | 'leading' | 'key_sentences';

export type CacheLayer = 'none' | 'memory' | 'persistent';

export type LimitingFactor = 'none' | 'char_cap' | 'token_budget';

export interface SourceIngestOptions {
  max_tokens?: number;
  overlap_tokens?: number;
  chunk_strategy?: ChunkStrategy;
  summary_mode?: SummaryMode;
  summary_sentence_count?: number;
}

export interface Source {
  id: string;
  title: string;
  url: string;
  domain: string;
  status: SourceStatus;
  addedDate: string;
  documentId: string | null;
  chunkCount: number;
  summary: string;
  finalUrl?: string | null;
  approxTokens?: number;
  htmlTokens?: number;
  tokensSavedEstimate?: number;
  cacheHit?: boolean;
  cacheLayer?: CacheLayer;
  revalidated?: boolean;
  truncated?: boolean;
  limitingFactor?: LimitingFactor;
}

export interface SourceChunk {
  index: number;
  headingPath: string;
  excerpt: string;
  tokenCount: number;
  charStart?: number | null;
  charEnd?: number | null;
  containsCode?: boolean;
  containsTable?: boolean;
  containsLinks?: boolean;
  linkCount?: number;
}
