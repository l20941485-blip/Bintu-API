export type SourceStatus = 'Ready' | 'Processing' | 'Failed';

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
}

export interface SourceChunk {
  index: number;
  headingPath: string;
  excerpt: string;
  tokenCount: number;
}
