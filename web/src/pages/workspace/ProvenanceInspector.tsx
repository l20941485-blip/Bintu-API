import { Link } from 'react-router-dom';
import type { ComponentProps } from 'react';
import type { CitationItem } from './answerAdapter';
import { CitationInspector } from './CitationInspector';

export interface InspectorSource {
  id: string;
  name: string;
  format: string;
  chunkCount: number | null;
  status: string;
  addedDate: string;
}

export interface ProvenanceInspectorProps {
  rightCollapsed: boolean;
  setRightCollapsed: (collapsed: boolean) => void;
  evidence: CitationItem[];
  selectedCitation: CitationItem | null;
  answer: ComponentProps<typeof CitationInspector>['answer'];
  sources: InspectorSource[];
  activeSourceId: string | null;
  selectProvenance: (sourceId: string, chunkId: string | null) => void;
  refreshSource: (sourceId: string) => void | Promise<void>;
  deleteSource: (sourceId: string) => void | Promise<void>;
}

export function ProvenanceInspector({
  rightCollapsed,
  setRightCollapsed,
  evidence,
  selectedCitation,
  answer,
  sources,
  activeSourceId,
  selectProvenance,
  refreshSource,
  deleteSource,
}: ProvenanceInspectorProps) {
  return rightCollapsed ? (
      <aside
        id="rightInspectorCollapsed"
        aria-label="Collapsed Provenance Inspector"
        className="no-print shrink-0 bg-surface border-t lg:border-t-0 lg:border-l border-line flex lg:flex-col items-center justify-between lg:justify-start gap-3 px-3 py-2 lg:w-12 lg:py-3.5"
      >
        <button
          id="rightInspectorExpandBtn"
          type="button"
          onClick={() => setRightCollapsed(false)}
          title="Expand provenance inspector"
          aria-label="Expand provenance inspector"
          className="p-2 rounded-xl bg-surface-muted hover:bg-line text-ink-soft transition-colors shrink-0"
        >
          <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M15 18l-6-6 6-6" />
          </svg>
        </button>
        <button
          type="button"
          onClick={() => setRightCollapsed(false)}
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted hover:text-accent transition-colors lg:[writing-mode:vertical-rl]"
        >
          Provenance
        </button>
      </aside>
    ) : (
      <aside
        id="rightInspector"
        aria-label="Provenance and Chunk Inspector"
        className="w-full lg:w-96 xl:w-[26rem] shrink-0 bg-surface border-t lg:border-t-0 lg:border-l border-line flex flex-col lg:overflow-hidden print-section-break"
      >
        <div className="px-4 sm:px-5 py-3.5 border-b border-line flex items-center justify-between gap-2 shrink-0">
          <div>
            <h2 className="text-base font-semibold tracking-tight">Provenance Inspector</h2>
            <p className="text-sm leading-relaxed text-ink-muted">
              Format metadata, chunk spans, refresh &amp; citations
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span
              id="inspectorModeTag"
              className="px-2.5 py-1 rounded-full text-xs font-mono bg-surface-muted text-ink-soft"
            >
              Ready
            </span>
            <button
              id="rightInspectorToggleBtn"
              type="button"
              onClick={() => setRightCollapsed(true)}
              title="Collapse provenance inspector"
              aria-label="Collapse provenance inspector"
              className="no-print p-1.5 rounded-xl bg-surface-muted hover:bg-line text-ink-muted transition-colors"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 18l6-6-6-6" />
              </svg>
            </button>
          </div>
        </div>

        <div id="inspectorBody" className="flex-1 min-h-0 overflow-y-auto p-4 sm:p-5 space-y-4">
        <CitationInspector
          evidence={evidence}
          selected={selectedCitation}
          onSelect={(c) => selectProvenance(c.sourceId, c.chunkId)}
          answer={answer}
        />

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold tracking-wide text-ink-soft">
                Ingested Sources
              </h3>
              <span id="sourceFilterLabel" className="text-sm text-ink-muted">
                Files, URLs &amp; Text
              </span>
            </div>
            <div id="indexedSourcesList" className="space-y-2">
              {sources.length === 0 ? (
                <p className="text-sm text-ink-muted">No sources ingested yet.</p>
              ) : (
                sources.map((src) => {
                  const isSelected = activeSourceId === src.id;
                  return (
                    <div
                      key={src.id}
                      data-src-id={src.id}
                      onClick={() => selectProvenance(src.id, null)}
                      className={`inspector-src-card p-3 rounded-2xl border transition-colors cursor-pointer ${
                        isSelected
                          ? 'border-accent bg-accent/5 dark:bg-accent/15'
                          : 'border-line bg-canvas hover:border-[#94A3B8]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold truncate">{src.name}</span>
                        <span className="font-mono text-xs px-2 py-0.5 rounded-full bg-surface border border-line shrink-0">
                          {src.format}
                        </span>
                      </div>
                      <div className="flex items-center justify-between text-sm text-ink-muted mt-1">
                        <span>
                          {src.chunkCount === null ? 'Chunks —' : src.chunkCount + ' chunks'} · {src.status}
                        </span>
                        <span>{src.addedDate}</span>
                      </div>
                      <div className="no-print flex items-center justify-end gap-2 mt-2 pt-1.5 border-t border-line/70 dark:border-line">
                        <Link
                          to={`/sources/${encodeURIComponent(src.id)}`}
                          data-details-src={src.id}
                          onClick={(e) => e.stopPropagation()}
                          className="text-xs font-medium text-accent hover:underline"
                        >
                          Details
                        </Link>
                        <button
                          type="button"
                          data-refresh-src={src.id}
                          onClick={(e) => {
                            e.stopPropagation();
                            void refreshSource(src.id);
                          }}
                          className="refresh-src-btn text-xs font-medium text-accent hover:underline"
                        >
                          Re-ingest
                        </button>
                        <button
                          type="button"
                          data-delete-src={src.id}
                          onClick={(e) => {
                            e.stopPropagation();
                            deleteSource(src.id);
                          }}
                          className="delete-src-btn text-xs font-medium text-rose-600 dark:text-rose-400 hover:underline"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>

        </div>
      </aside>
  );
}
