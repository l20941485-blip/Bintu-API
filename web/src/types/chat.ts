import type { Citation } from './citation';

export type Confidence = 'high' | 'medium' | 'low';

export type VerificationSummary =
  | 'none'
  | 'verified'
  | 'partial'
  | 'source_unavailable'
  | 'unverified';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  confidence?: Confidence;
  verificationSummary?: VerificationSummary;
  insufficientEvidence?: boolean;
  abstentionReason?: string | null;
  isError?: boolean;
  errorKind?: 'no_source';
  timestamp: string;
}

export interface AnswerResult {
  answer: string;
  citations: Citation[];
  confidence: Confidence;
  verificationSummary: VerificationSummary;
  hasRelevantInfo: boolean;
  insufficientEvidence: boolean;
  abstentionReason: string | null;
}
