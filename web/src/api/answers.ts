import { z } from 'zod';
import type { AnswerResult } from '../types/chat';
import type { Citation } from '../types/citation';
import { apiRequest } from './client';

const backendCitationSchema = z.object({
  chunk_id: z.string(),
  revision_id: z.string(),
  document_id: z.string(),
  source_url: z.string(),
  final_url: z.string().nullable().optional(),
  heading_path: z.array(z.string()).optional(),
  char_start: z.number().int().nullable().optional(),
  char_end: z.number().int().nullable().optional(),
  verification_status: z.enum(['verified', 'source_unavailable', 'unverified']),
  quote: z.string().optional().default(''),
  citation_origin: z
    .enum(['exact_source_span', 'chunk_evidence', 'bounded_excerpt'])
    .optional()
    .default('chunk_evidence'),
});

const backendAnswerResponseSchema = z.object({
  answer: z.string(),
  insufficient_evidence: z.boolean(),
  abstention_reason: z.string().nullable().optional(),
  citations: z.array(backendCitationSchema),
});

export async function askSourceQuestion(
  sourceId: string,
  question: string
): Promise<AnswerResult> {
  const raw = await apiRequest<unknown>(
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

  const parsed = backendAnswerResponseSchema.safeParse(raw);
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    const path = issue?.path?.length ? issue.path.join('.') : 'root';
    throw new Error(`Invalid answer response at ${path}: ${issue?.message ?? 'schema mismatch'}`);
  }

  const result = parsed.data;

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
