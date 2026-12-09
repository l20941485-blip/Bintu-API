import type { Citation } from './citation';

export type Confidence = 'high' | 'medium' | 'low';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  confidence?: Confidence;
  insufficientEvidence?: boolean;
  abstentionReason?: string | null;
  isError?: boolean;
  timestamp: string;
}

export interface AnswerResult {
  answer: string;
  citations: Citation[];
  confidence: Confidence;
  hasRelevantInfo: boolean;
  insufficientEvidence: boolean;
  abstentionReason: string | null;
}
