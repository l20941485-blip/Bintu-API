import { useState } from 'react';
import { AddSourceForm } from '../components/sources/AddSourceForm';
import { UploadSourceForm } from '../components/sources/UploadSourceForm';
import { SourceCard } from '../components/sources/SourceCard';
import { QuestionInput } from '../components/chat/QuestionInput';
import { AnswerCard } from '../components/chat/AnswerCard';
import { useSources } from '../hooks/useSources';
import { useAskSource } from '../hooks/useAskSource';
import type { Source } from '../types/source';

function AskPanel({ source }: { source: Source }) {
  const { messages, isLoading, ask } = useAskSource(source.documentId ?? source.id);

  return (
    <section className="flex flex-col gap-4" aria-label={`Ask ${source.title}`}>
      <div>
        <h2 className="text-base font-semibold text-slate-800">{source.title}</h2>
        <p className="text-xs text-slate-500">{source.domain}</p>
      </div>

      <div className="flex flex-col gap-3" aria-live="polite">
        {messages.length === 0 && (
          <p className="text-sm text-slate-500">
            Ask a question. Answers come with citations from this source, or a clear note when
            the source does not contain enough evidence.
          </p>
        )}
        {messages.map((message) => {
          if (message.role === 'user') {
            return (
              <div
                key={message.id}
                className="self-end max-w-[85%] rounded-lg bg-primary-600 px-3 py-2 text-sm text-white"
              >
                {message.content}
              </div>
            );
          }
          if (message.isError || !message.confidence) {
            return (
              <div
                key={message.id}
                role={message.isError ? 'alert' : undefined}
                className={`rounded-lg border px-3 py-2 text-sm ${
                  message.isError
                    ? 'border-red-200 bg-red-50 text-red-700'
                    : 'border-slate-200 bg-white text-slate-700'
                }`}
              >
                {message.content}
              </div>
            );
          }
          return (
            <AnswerCard
              key={message.id}
              answer={message.content}
              citations={message.citations ?? []}
              confidence={message.confidence}
              hasRelevantInfo={!message.insufficientEvidence}
              insufficientEvidence={message.insufficientEvidence}
              abstentionReason={message.abstentionReason}
            />
          );
        })}
      </div>

      <QuestionInput onAsk={ask} isLoading={isLoading} disabled={source.status !== 'Ready'} />
    </section>
  );
}

export function ResearchPage() {
  const { data: sources, isLoading, error } = useSources();
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const selected = sources?.find((s) => s.id === selectedId) ?? null;

  return (
    <div className="max-w-screen-2xl mx-auto px-4 sm:px-6 lg:px-8 py-6 grid gap-6 lg:grid-cols-[380px_1fr]">
      <aside className="flex flex-col gap-4" aria-label="Sources">
        <AddSourceForm />
        <UploadSourceForm />

        {isLoading && <p className="text-sm text-slate-500">Loading sources…</p>}
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error instanceof Error ? error.message : 'Could not load sources.'}
          </p>
        )}
        {sources && sources.length === 0 && (
          <p className="text-sm text-slate-500">
            No sources yet. Add a URL or upload a document to get started.
          </p>
        )}

        <div className="flex flex-col gap-2">
          {sources?.map((source) => (
            <SourceCard
              key={source.id}
              source={source}
              isSelected={source.id === selectedId}
              onSelect={(s) => setSelectedId(s.id)}
              onAsk={(s) => setSelectedId(s.id)}
            />
          ))}
        </div>
      </aside>

      <main>
        {selected ? (
          <AskPanel key={selected.id} source={selected} />
        ) : (
          <p className="text-sm text-slate-500">Select a source to ask questions about it.</p>
        )}
      </main>
    </div>
  );
}

export default ResearchPage;
