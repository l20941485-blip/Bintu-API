import type { RefObject } from 'react';
import type { ChatMessage } from './answerAdapter';
import { BrandMark } from './BrandMark';
import { citationColor } from './citationColor';
import { pendingLabel } from './emptyState';
import { formatAnswerText } from './exportText';
import { TONES, answerState, badgeLabel } from './messageState';
import { renderFormattedAnswer } from './renderFormattedAnswer';

export interface ConversationPaneProps {
  threadFeedRef: RefObject<HTMLDivElement>;
  promptInputRef: RefObject<HTMLTextAreaElement>;
  messages: ChatMessage[];
  emptyCopy: { title: string; body: string };
  activeSourceName: string | null;
  sendingPrompt: boolean;
  prompt: string;
  setPrompt: (value: string) => void;
  submitPrompt: () => void;
  selectProvenance: (sourceId: string, chunkId: string | null) => void;
  copyText: (text: string, label: string) => void | Promise<void>;
}

export function ConversationPane({
  threadFeedRef,
  promptInputRef,
  messages,
  emptyCopy,
  activeSourceName,
  sendingPrompt,
  prompt,
  setPrompt,
  submitPrompt,
  selectProvenance,
  copyText,
}: ConversationPaneProps) {
  return (
    <main
      id="centerPane"
      className="relative flex-1 min-w-0 flex flex-col bg-canvas lg:overflow-hidden"
    >
                  {/* Scrollable Conversation Feed */}
      <div
        ref={threadFeedRef}
        id="threadFeed"
        className="flex-1 min-h-0 overflow-y-auto px-4 sm:px-6 pt-6 pb-56 space-y-6"
      >
        <div className="max-w-4xl mx-auto space-y-6">
          {/* Dynamic Conversation Turns */}
          <div id="messagesContainer" className="space-y-5">
            {messages.length === 0 ? (
              <div className="text-center py-10 px-4 rounded-3xl border border-dashed border-line-strong bg-white/60 dark:bg-surface/60">
                <p className="text-xs font-medium">{emptyCopy.title}</p>
                <p className="text-xs text-ink-muted mt-1">
                  {emptyCopy.body}
                </p>
              </div>
            ) : (
              messages.map((msg) => {
                if (msg.role === 'user') {
                  return (
                    <div key={msg.id} className="card-enter print-avoid-break flex justify-end">
                      <div className="max-w-2xl rounded-3xl rounded-tr-lg bg-accent text-white px-4 py-3 text-sm shadow-card">
                        {msg.text}
                      </div>
                    </div>
                  );
                }

                const state = answerState(msg);
                const tone = TONES[state];
                const citations = msg.citations || [];
                return (
                  <article
                    key={msg.id}
                    className={`card-enter print-avoid-break bg-surface border ${tone.border} rounded-3xl p-4 sm:p-5 shadow-card space-y-3`}
                  >
                    <div className="flex items-start gap-3">
                      <div
                        className={`w-8 h-8 rounded-2xl ${tone.avatar} flex items-center justify-center shrink-0 mt-0.5`}
                      >
                        <BrandMark className="w-4 h-4" />
                      </div>

                      <div className="min-w-0 flex-1 space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-sm font-semibold">Bintu RAG</span>
                          <span
                            className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${tone.badge}`}
                          >
                            {badgeLabel(state, msg.confidence)}
                          </span>
                        </div>

                        <div className="whitespace-pre-line text-[15px] font-medium leading-relaxed text-ink">
                          {renderFormattedAnswer(msg.answer || '', citations, (srcId, chkId) =>
                            selectProvenance(srcId, chkId)
                          )}
                        </div>

                        {state === 'abstained' && (
                <div className="rounded-xl border border-amber-200 dark:border-amber-800 bg-amber-50/70 dark:bg-amber-950/30 p-3 text-xs leading-relaxed text-amber-950 dark:text-amber-200 space-y-1">
                  <div className="font-semibold">No answer given</div>
                  <div>Bintu found too little verified evidence in the selected source, so it did not answer. No citations are shown.</div>
                  {msg.abstentionReason && msg.abstentionReason !== msg.answer && (
                    <div>Reason: {msg.abstentionReason}</div>
                  )}
                </div>
              )}

              {citations.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 pt-2 border-t border-line">
                            {citations.map((c) => (
                              <button
                                key={`${msg.id}-${c.ref}-${c.chunkId}`}
                                type="button"
                                data-source-id={c.sourceId}
                                data-chunk-id={c.chunkId}
                                onClick={() => selectProvenance(c.sourceId, c.chunkId)}
                                className="inspect-citation-chip inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl text-xs bg-surface-muted hover:bg-line border border-line transition-colors"
                              >
                                <span className={`font-mono font-semibold ${citationColor(c.ref).text}`}>
                                  [{c.ref}]
                                </span>
                                <span className="font-medium truncate max-w-[180px]">
                                  {c.docName}
                                </span>
                                <span className="font-mono text-xs px-1.5 py-0.5 rounded bg-surface text-ink-muted">
                                  {c.format}
                                </span>
                              </button>
                            ))}
                          </div>
                        )}
                                                  {state !== 'error' && (
                        <div className="no-print pt-1">
                          <button
                            type="button"
                            onClick={() => void copyText(formatAnswerText(msg), 'Answer')}
                            className="text-xs font-medium text-ink-muted hover:text-accent transition-colors"
                          >
                            Copy answer
                          </button>
                        </div>
                      )}
                      </div>
                    </div>
                  </article>
                );
              })
            )}
          </div>
          {sendingPrompt && (
            <div
              role="status"
              aria-live="polite"
              className="card-enter flex items-center gap-3 rounded-3xl border border-line bg-surface px-4 py-3 text-sm text-ink-muted"
            >
              <span className="inline-block w-2 h-2 rounded-full bg-accent animate-pulse" />
              <span>{pendingLabel(activeSourceName)}</span>
            </div>
          )}
        </div>
      </div>

      {/* Floating Composer Card */}
      <div
        id="composerBar"
        className="no-print pointer-events-none absolute inset-x-0 bottom-0 z-10 px-4 sm:px-6 pt-10 pb-5 [--fade:#F8FAFD] dark:[--fade:#0F1115] bg-[linear-gradient(to_top,var(--fade)_55%,transparent)]"
      >
        <form
          id="composerForm"
          onSubmit={(e) => {
            e.preventDefault();
            submitPrompt();
          }}
          className="pointer-events-auto max-w-2xl mx-auto"
        >
          <p className="px-2 pb-1.5 text-xs text-ink-muted truncate">
            {activeSourceName ? `Asking: ${activeSourceName}` : 'No source selected. Pick one in the Sources panel.'}
          </p>
          <div className="flex items-center gap-2.5 bg-surface-muted border border-line-strong/80 dark:border-line-strong focus-within:border-accent rounded-3xl px-4 py-2 shadow-float transition-colors">
            <textarea
              ref={promptInputRef}
              id="promptInput"
              rows={1}
              value={prompt}
              onChange={(e) => {
                setPrompt(e.target.value);
                e.target.style.height = 'auto';
                e.target.style.height = `${Math.min(e.target.scrollHeight, 144)}px`;
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  submitPrompt();
                }
              }}
              placeholder="Ask Bintu"
              aria-label="Ask a question about your indexed documents"
              className="flex-1 bg-transparent resize-none max-h-36 text-base leading-6 text-ink dark:text-ink placeholder-[#64748B] focus:outline-none py-2"
            />
            <button
              id="sendPromptBtn"
              type="submit"
              disabled={sendingPrompt}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-accent hover:bg-accent-hover disabled:opacity-50 text-white text-[15px] font-medium leading-6 shrink-0 transition-colors"
            >
              <span>Ask</span>
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="22" y1="2" x2="11" y2="13" />
                <polygon points="22 2 15 22 11 13 2 9 22 2" />
              </svg>
            </button>
          </div>
          <p className="mt-2 text-center text-xs text-ink-muted">
            Bintu can make mistakes.
          </p>
        </form>
      </div>
    </main>
  );
}
