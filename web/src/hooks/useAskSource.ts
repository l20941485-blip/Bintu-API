import { useState, useCallback } from 'react';
import type { ChatMessage, AnswerResult } from '../types/chat';
import { askSourceQuestion } from '../api/answers';

export function useAskSource(sourceId: string | null) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [lastResult, setLastResult] = useState<AnswerResult | null>(null);

  const ask = useCallback(
    async (question: string) => {
      if (!sourceId || !question.trim()) return;

      const userMessage: ChatMessage = {
        id: `msg-${Date.now()}`,
        role: 'user',
        content: question,
        timestamp: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, userMessage]);
      setIsLoading(true);

      try {
        const result = await askSourceQuestion(sourceId, question);
        setLastResult(result);

        const assistantContent = result.insufficientEvidence
          ? result.abstentionReason ||
            result.answer ||
            'Insufficient evidence in this source to answer reliably.'
          : result.answer;

        const assistantMessage: ChatMessage = {
          id: `msg-${Date.now() + 1}`,
          role: 'assistant',
          content: assistantContent,
          citations: result.citations,
          confidence: result.confidence,
          insufficientEvidence: result.insufficientEvidence,
          abstentionReason: result.abstentionReason,
          timestamp: new Date().toISOString(),
        };

        setMessages((prev) => [...prev, assistantMessage]);
      } catch (err) {
        const errorMessage: ChatMessage = {
          id: `msg-${Date.now() + 1}`,
          role: 'assistant',
          content:
            err instanceof Error && err.message
              ? err.message
              : 'An error occurred while searching the source. Please try again.',
          isError: true,
          timestamp: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, errorMessage]);
      } finally {
        setIsLoading(false);
      }
    },
    [sourceId]
  );

  const clearConversation = useCallback(() => {
    setMessages([]);
    setLastResult(null);
  }, []);

  return {
    messages,
    isLoading,
    lastResult,
    ask,
    clearConversation,
  };
}
