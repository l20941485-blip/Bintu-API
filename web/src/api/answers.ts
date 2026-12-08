import type { AnswerResult } from '../types/chat';
import type { Citation } from '../types/citation';
import { apiRequest } from './client';

interface BackendCitation {
  chunk_id: string;
  revision_id: string;
  document_id: string;
  source_url: string;
  final_url?: string | null;
  heading_path?: string[];
  char_start?: number | null;
  char_end?: number | null;
  quote: string;
  citation_origin: string;
  verification_status: string;
}

interface BackendAnswerResponse {
  answer: string;
  insufficient_evidence: boolean;
  abstention_reason?: string | null;
  citations: BackendCitation[];
}

export async function askSourceQuestion(
  sourceId: string,
  question: string
): Promise<AnswerResult> {
  const result = await apiRequest<BackendAnswerResponse>(
    '/api/v1/mobile/rag/answers',
    {
      method: 'POST',
      body: JSON.stringify({
        query: question,
        limit: 5,
        document_id: sourceId,
      }),
    }
  );

  const citations: Citation[] = result.citations.map((citation, index) => {
    const resolvedUrl = citation.final_url || citation.source_url;
    const headingPathList = citation.heading_path ?? [];

    return {
      number: index + 1,
      sourceTitle: resolvedUrl,
      sourceUrl: resolvedUrl,
      canonicalUrl: citation.source_url,
      finalUrl: citation.final_url ?? null,
      headingPath: headingPathList.join(' > '),
      headingPathList,
      excerpt: citation.quote,
      documentId: citation.document_id,
      revisionId: citation.revision_id,
      chunkId: citation.chunk_id,
      charStart: citation.char_start ?? null,
      charEnd: citation.char_end ?? null,
      citationOrigin: citation.citation_origin,
      verificationStatus: citation.verification_status,
    };
  });

  const confidence = result.insufficient_evidence
    ? 'low'
    : citations.length > 0
      ? 'high'
      : 'medium';

  return {
    answer: result.answer,
    citations,
    confidence,
    hasRelevantInfo: !result.insufficient_evidence,
    insufficientEvidence: result.insufficient_evidence,
    abstentionReason: result.abstention_reason ?? null,
  };
}
