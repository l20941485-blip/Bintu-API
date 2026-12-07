import type { AnswerResult } from '../types/chat';
import { findMockAnswer } from '../mocks/answers';

export async function askSourceQuestion(
  sourceId: string,
  question: string
): Promise<AnswerResult> {
  // Simulate network delay
  await new Promise((resolve) => setTimeout(resolve, 1200));

  const result = findMockAnswer(sourceId, question);
  return result;
}
