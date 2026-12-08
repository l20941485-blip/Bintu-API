import type { AnswerResult } from '../types/chat';
import * as answerApi from '../api/answers';

export async function askSourceQuestion(
  sourceId: string,
  question: string
): Promise<AnswerResult> {
  return answerApi.askSourceQuestion(sourceId, question);
}
