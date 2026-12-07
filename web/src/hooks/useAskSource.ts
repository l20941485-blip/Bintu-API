import { useState, useCallback } from 'react';
import type { ChatMessage, AnswerResult } from '../types/chat';
import * as answerService from '../services/mockAnswerService';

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
        const result = await answerService.askSourceQuestion(sourceId, question);
        setLastResult(result);

        const assistantMessage: ChatMessage = {
          id: `msg-${Date.now() + 1}`,
          role: 'assistant',
          content: result.hasRelevantInfo
            ? result.answer
            : 'No relevant information found in this source.',
          citations: result.citations,
          confidence: result.confidence,
          timestamp: new Date().toISOString(),
        };

        setMessages((prev) => [...prev, assistantMessage]);
      } catch {
        const errorMessage: ChatMessage = {
          id: `msg-${Date.now() + 1}`,
          role: 'assistant',
          content: 'An error occurred while searching the source. Please try again.',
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
