import type { ChatMessage as ApiMessage } from '../../types/chat';
import type { Citation } from '../../types/citation';

export interface CitationItem {
  ref: string;
  sourceId: string;
  chunkId: string;
  docName: string;
  format: string;
  locator: string;
  excerpt: string;
  verification: NonNullable<Citation['verificationStatus']>;
  origin: NonNullable<Citation['citationOrigin']>;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text?: string;
  answer?: string;
  abstained?: boolean;
  isError?: boolean;
  confidence?: string;
  citations?: CitationItem[];
}

export interface SourceMeta {
  name: string;
  format: string;
}

export function verificationLabel(citations: CitationItem[]): string {
  if (citations.length === 0) return 'No citations';
  if (citations.every((c) => c.verification === 'verified')) return 'Verified citations';
  if (citations.some((c) => c.verification === 'verified')) return 'Partly verified';
  if (citations.every((c) => c.verification === 'source_unavailable')) return 'Source unavailable';
  return 'Unverified citations';
}

export function toThreadMessage(
  message: ApiMessage,
  sources: Record<string, SourceMeta>
): ChatMessage {
  if (message.role === 'user') {
    return { id: message.id, role: 'user', text: message.content };
  }
  if (message.isError) {
    return { id: message.id, role: 'assistant', isError: true, answer: message.content, confidence: 'Request failed' };
  }
  const citations: CitationItem[] = (message.citations ?? []).map((c) => {
    const meta = c.documentId ? sources[c.documentId] : undefined;
    return {
      ref: `S${c.number}`,
      sourceId: c.documentId ?? '',
      chunkId: c.chunkId ?? '',
      docName: meta?.name ?? c.sourceTitle,
      format: meta?.format ?? '',
      locator: c.headingPath || 'Document',
      excerpt: c.excerpt,
      verification: c.verificationStatus ?? 'unverified',
      origin: c.citationOrigin ?? 'chunk_evidence',
    };
  });
  if (message.insufficientEvidence) {
    return {
      id: message.id,
      role: 'assistant',
      abstained: true,
      answer: message.content,
      confidence: `Abstained${message.abstentionReason ? ` · ${message.abstentionReason}` : ''}`,
      citations: [],
    };
  }
  return {
    id: message.id,
    role: 'assistant',
    answer: message.content,
    confidence: verificationLabel(citations),
    citations,
  };
}
