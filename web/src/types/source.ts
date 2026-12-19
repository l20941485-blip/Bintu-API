export type SourceStatus = 'Ready' | 'Processing' | 'Failed';

export interface SourceIngestOptions {
  max_tokens?: number;
  overlap_tokens?: number;
}

export interface Source {
  id: string;
  documentId: string;
  title: string;
  url: string;
  domain: string;
  status: SourceStatus;
  addedDate: string;
  updatedDate: string;
  /** Null when unknown: the list endpoint does not return chunk counts. */
  chunkCount: number | null;
  revisionCount: number | null;
  finalUrl: string | null;
}

export interface SourceChunk {
  chunkId: string;
  index: number;
  headingPath: string;
  excerpt: string;
}
