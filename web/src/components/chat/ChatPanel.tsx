import { useRef, useEffect } from 'react';
import type { Source } from '../../types/source';
import { QuestionInput } from './QuestionInput';
import { AnswerCard } from './AnswerCard';
import { EmptyState } from '../common/EmptyState';
import { useAskSource } from '../../hooks/useAskSource';
import { Button } from '../common/Button';

interface ChatPanelProps {
  selectedSource: Source | null;
  isDetailsOpen?: boolean;
  onToggleDetails?: () => void;
}

export function ChatPanel({
  selectedSource,
  isDetailsOpen = false,
  onToggleDetails,
}: ChatPanelProps) {
  const { messages, isLoading, lastResult, ask, clearConversation } =
    useAskSource(selectedSource?.id ?? null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  if (!selectedSource) {
    return (
      <div className="flex items-center justify-center h-full p-6">
        <EmptyState
          icon="💬"
          title="Select a source to begin"
          description="Choose a source from the library, then ask questions about its content."
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <div className="p-4 border-b border-slate-200 bg-white">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-slate-800 truncate">
              {selectedSource.title}
            </h2>
            <p className="text-xs text-slate-500 truncate" title={selectedSource.url}>
              {selectedSource.url}
            </p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {onToggleDetails && (
              <Button
                size="sm"
                variant="secondary"
                onClick={onToggleDetails}
                aria-expanded={isDetailsOpen}
              >
                {isDetailsOpen ? 'Hide details' : 'Details'}
              </Button>
            )}
            {messages.length > 0 && (
              <Button size="sm" variant="ghost" onClick={clearConversation}>
                Clear conversation
              </Button>
            )}
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4" aria-live="polite">
        {messages.length === 0 && !isLoading && (
          <EmptyState
            icon="🔍"
            title="Ask a question"
            description={`Ask anything about "${selectedSource.title}". Answers will be grounded in this source with citations.`}
          />
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={msg.role === 'user' ? 'flex justify-end' : ''}>
            {msg.role === 'user' ? (
              <div className="max-w-[80%] px-4 py-2 rounded-lg bg-primary-50 border border-primary-200">
                <p className="text-sm text-primary-900">{msg.content}</p>
              </div>
            ) : (
              <div className="w-full">
                {msg.isError ? (
                  <div className="p-4 rounded-lg border border-red-200 bg-red-50">
                    <p className="text-sm text-red-800">{msg.content}</p>
                  </div>
                ) : msg.citations && msg.confidence ? (
                  <AnswerCard
                    answer={msg.content}
                    citations={msg.citations}
                    confidence={msg.confidence}
                    hasRelevantInfo={!msg.insufficientEvidence}
                    insufficientEvidence={msg.insufficientEvidence}
                    abstentionReason={msg.abstentionReason}
                  />
                ) : (
                  <div className="p-4 rounded-lg border border-slate-200 bg-white">
                    <p className="text-sm text-slate-700">{msg.content}</p>
                  </div>
                )}
              </div>
            )}
          </div>
        ))}

        {isLoading && (
          <div className="flex items-center gap-2 text-sm text-slate-500">
            <div className="flex gap-1">
              <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <span className="w-2 h-2 bg-primary-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
            <span>Searching source…</span>
          </div>
        )}

        {lastResult && !isLoading && messages.length > 0 && messages[messages.length - 1]?.role === 'assistant' && (
          <div ref={messagesEndRef} />
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="p-4 border-t border-slate-200 bg-white">
        <QuestionInput
          onAsk={ask}
          isLoading={isLoading}
          disabled={selectedSource.status !== 'Ready'}
        />
      </div>
    </div>
  );
}
