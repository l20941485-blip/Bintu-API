import { z } from 'zod';
import type { AnswerResult } from '../types/chat';
import type { Citation } from '../types/citation';
import { apiRequest } from './client';

export const backendCitationSchema = z.object({
  chunk_id: z.string(),
  revision_id: z.string(),
  document_id: z.string(),
  source_url: z.string(),
  final_url: z.string().nullable().optional(),
  heading_path: z.array(z.string()).optional(),
  char_start: z.number().int().nullable().optional(),
  char_end: z.number().int().nullable().optional(),
  source_metadata: z
    .object({
      authors: z.array(z.string()).optional(),
      year: z.number().int().optional(),
      doi: z.string().optional(),
      container: z.string().optional(),
      title: z.string().optional(),
    })
    .nullish()
    .catch(undefined),
  verification_status: z
    .enum(['verified', 'source_unavailable', 'unverified'])
    .catch('unverified'),
  quote: z.string().optional().default(''),
  citation_origin: z
    .enum(['exact_source_span', 'chunk_evidence', 'bounded_excerpt'])
    .optional()
    .default('chunk_evidence'),
});

export const backendAnswerResponseSchema = z.object({
  answer: z.string(),
  insufficient_evidence: z.boolean(),
  abstention_reason: z.string().nullable().optional().default(null),
  citations: z.array(backendCitationSchema).default([]),
  verification_summary: z
    .enum(['none', 'verified', 'partial', 'source_unavailable', 'unverified'])
    .catch('unverified'),
  confidence: z.enum(['high', 'medium', 'low']).catch('low'),
});

export type BackendCitationPayload = z.infer<typeof backendCitationSchema>;
export type BackendAnswerResponsePayload = z.infer<typeof backendAnswerResponseSchema>;

export function parseAnswerResponse(raw: unknown, label = 'answer'): BackendAnswerResponsePayload {
  const parsed = backendAnswerResponseSchema.safeParse(raw);
  if (!parsed.success) {
    const issue = parsed.error.issues[0];
    const path = issue?.path?.length ? issue.path.join('.') : 'root';
    throw new Error(`Invalid ${label} response at ${path}: ${issue?.message ?? 'schema mismatch'}`);
  }
  return parsed.data;
}

export function mapAnswerResponseToResult(payload: BackendAnswerResponsePayload): AnswerResult {
  const citations: Citation[] = payload.citations.map((citation, index) => {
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
      sourceMetadata: citation.source_metadata ?? undefined,
    };
  });

  return {
    answer: payload.answer,
    citations,
    confidence: payload.confidence,
    verificationSummary: payload.verification_summary,
    hasRelevantInfo: !payload.insufficient_evidence,
    insufficientEvidence: payload.insufficient_evidence,
    abstentionReason: payload.abstention_reason ?? null,
  };
}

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
        document_id: sourceId,
      }),
    }
  );

  const result = parseAnswerResponse(raw, 'answer');
  return mapAnswerResponseToResult(result);
}
