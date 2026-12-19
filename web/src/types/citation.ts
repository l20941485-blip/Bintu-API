export interface SourceMetadata {
  title?: string;
  authors?: string[];
  year?: number;
  doi?: string;
  container?: string;
}

export interface Citation {
  number: number;
  sourceTitle: string;
  sourceUrl: string;
  canonicalUrl?: string;
  finalUrl?: string | null;
  headingPath: string;
  headingPathList?: string[];
  excerpt: string;
  documentId?: string;
  revisionId?: string;
  chunkId?: string;
  charStart?: number | null;
  charEnd?: number | null;
  citationOrigin?: string;
  verificationStatus?: string;
  sourceMetadata?: SourceMetadata;
}
