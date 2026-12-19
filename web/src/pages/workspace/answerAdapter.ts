import type { ChatMessage as ApiMessage, VerificationSummary } from '../../types/chat';
import type { Citation, SourceMetadata } from '../../types/citation';
import { formatAnswerText } from './answerText';

export interface CitationItem {
  ref: string;
  sourceId: string;
  chunkId: string;
  docName: string;
  format: string;
  locator: string;
  sourceUrl?: string;
  sourceMetadata?: SourceMetadata;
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
  abstentionReason?: string | null;
  isError?: boolean;
  confidence?: string;
  citations?: CitationItem[];
}

export interface SourceMeta {
  name: string;
  format: string;
}

const SUMMARY_LABELS: Record<VerificationSummary, string> = {
  none: 'No citations',
  verified: 'Verified citations',
  partial: 'Partly verified',
  source_unavailable: 'Source unavailable',
  unverified: 'Unverified citations',
};

export function verificationLabel(summary: VerificationSummary | undefined): string {
  return SUMMARY_LABELS[summary ?? 'unverified'];
}

export function toThreadMessage(
  message: ApiMessage,
  sources: Record<string, SourceMeta>
): ChatMessage {
  if (message.role === 'user') {
    return { id: message.id, role: 'user', text: message.content };
  }
  if (message.isError) {
    return {
      id: message.id,
      role: 'assistant',
      isError: true,
      answer: message.content,
      confidence: message.errorKind === 'no_source' ? 'Needs a source' : 'Request failed',
    };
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
      sourceUrl: c.sourceUrl,
      sourceMetadata: c.sourceMetadata,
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
      abstentionReason: message.abstentionReason ?? null,
      answer: message.content,
      confidence: `Abstained${message.abstentionReason ? ` · ${message.abstentionReason}` : ''}`,
      citations: [],
    };
  }
  return {
    id: message.id,
    role: 'assistant',
    answer: formatAnswerText(message.content),
    confidence: verificationLabel(message.verificationSummary),
    citations,
  };
}
