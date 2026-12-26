import type { Dispatch, RefObject, SetStateAction } from 'react';
import type { ToastMessage } from './toastTypes';
import type { IngestTab, UploadQueueItem } from './ingestTypes';
import { formatBytes } from './formatBytes';

export interface IngestionHubProps {
  hubOpen: boolean;
  leftCollapsed: boolean;
  activeIngestTab: IngestTab;
  setActiveIngestTab: Dispatch<SetStateAction<IngestTab>>;
  activeJobsCount: number;
  dropActive: boolean;
  setDropActive: Dispatch<SetStateAction<boolean>>;
  filePickerRef: RefObject<HTMLInputElement>;
  ingestFiles: (files: FileList | File[] | null) => void | Promise<void>;
  singleUrl: string;
  setSingleUrl: Dispatch<SetStateAction<string>>;
  batchUrls: string;
  setBatchUrls: Dispatch<SetStateAction<string>>;
  ingestUrlList: (urls: string[]) => void | Promise<void>;
  rawTitle: string;
  setRawTitle: Dispatch<SetStateAction<string>>;
  rawText: string;
  setRawText: Dispatch<SetStateAction<string>>;
  ingestRawText: (title: string, text: string) => void | Promise<void>;
  uploadQueue: UploadQueueItem[];
  setUploadQueue: Dispatch<SetStateAction<UploadQueueItem[]>>;
  pushToast: (text: string, tone?: ToastMessage['tone']) => void;
}

export function IngestionHub({
  pushToast,
  hubOpen,
  leftCollapsed,
  activeIngestTab,
  setActiveIngestTab,
  activeJobsCount,
  dropActive,
  setDropActive,
  filePickerRef,
  ingestFiles,
  singleUrl,
  setSingleUrl,
  batchUrls,
  setBatchUrls,
  ingestUrlList,
  rawTitle,
  setRawTitle,
  rawText,
  setRawText,
  ingestRawText,
  uploadQueue,
  setUploadQueue,
}: IngestionHubProps) {
  return (
        <section
        id="ingestionHubPanel"
        hidden={!hubOpen}
        aria-label="Multi-Format File, URL, and Raw Text Ingestion"
        className={`no-print border-b border-line bg-white/80 dark:bg-canvas px-3 py-3 max-h-[52vh] overflow-y-auto shrink-0 ${
          leftCollapsed ? 'lg:hidden' : ''
        }`}
      >
        <div className="max-w-4xl mx-auto space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div role="tablist" aria-label="Ingestion source" className="inline-flex rounded-2xl bg-surface-muted p-1 border border-line">
              {(
                [
                  ['files', 'Files (PDF / Doc / Sheet)'],
                  ['urls', 'URL & Batch URLs'],
                  ['raw', 'Raw Text / Markdown'],
                ] as const
              ).map(([tabKey, tabLabel]) => {
                const active = activeIngestTab === tabKey;
                return (
                  <button
                    key={tabKey}
                    type="button"
                    data-ingest-tab={tabKey}
                    role="tab"
                    aria-selected={active}
                    onClick={() => setActiveIngestTab(tabKey)}
                    className={`ingest-tab-btn px-3 py-1 rounded-xl text-xs transition-colors ${
                      active
                        ? 'font-semibold bg-surface text-accent shadow-sm'
                        : 'font-medium text-ink-muted hover:text-ink dark:hover:text-white'
                    }`}
                  >
                    {tabLabel}
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-2 text-xs text-ink-muted">
              <span
                id="activeJobsBadge"
                className="font-mono px-2 py-0.5 rounded-full bg-surface-muted"
              >
                {activeJobsCount} active job{activeJobsCount === 1 ? '' : 's'}
              </span>
              <button
                id="clearQueueBtn"
                type="button"
                onClick={() =>
                  setUploadQueue((prev) =>
                    prev.filter((item) => item.progress < 100 && !item.error)
                  )
                }
                className="px-2.5 py-1 rounded-xl font-medium bg-surface-muted hover:bg-line text-ink-muted dark:text-ink-soft transition-colors"
              >
                Clear Done
              </button>
            </div>
          </div>

          {/* Tab 1: File Upload Dropzone */}
          <div id="ingestTabFiles" className={activeIngestTab === 'files' ? '' : 'hidden'}>
            <div
              id="dropzoneBox"
              tabIndex={0}
              role="button"
              onClick={() => filePickerRef.current?.click()}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  filePickerRef.current?.click();
                }
              }}
              onDragOver={(e) => {
                e.preventDefault();
                setDropActive(true);
              }}
              onDragLeave={() => setDropActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDropActive(false);
                if (e.dataTransfer?.files?.length) {
                  void ingestFiles(e.dataTransfer.files);
                }
              }}
              aria-label="Drop PDF, Word, or Spreadsheet files here or click to browse"
              className={`border-2 border-dashed rounded-2xl p-3 sm:p-3.5 transition-all cursor-pointer ${
                dropActive
                  ? 'border-accent bg-accent/5'
                  : 'border-line-strong hover:border-accent dark:hover:border-accent bg-canvas'
              }`}
            >
              <input
                ref={filePickerRef}
                id="filePickerInput"
                type="file"
                multiple
                accept=".pdf,.doc,.docx,.csv,.tsv,.xls,.xlsx,.ods,.txt,.md,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/csv,text/tab-separated-values,application/vnd.ms-excel,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.oasis.opendocument.spreadsheet,text/plain,text/markdown"
                onChange={(e) => {
                  void ingestFiles(e.target.files);
                  e.target.value = '';
                }}
                className="hidden"
              />
              <div className="flex flex-col items-center justify-center gap-1.5 py-1.5 text-center">
                <div className="w-8 h-8 rounded-xl bg-accent/10 text-accent flex items-center justify-center">
                  <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                    <polyline points="17 8 12 3 7 8" />
                    <line x1="12" y1="3" x2="12" y2="15" />
                  </svg>
                </div>
                <p className="text-xs font-medium text-ink-soft">
                  Drop files here or click to browse
                </p>
                <p className="text-xs text-ink-muted">
                  PDF, Word, CSV, Excel, text and Markdown
                </p>
              </div>
          </div>
          </div>

          {/* Tab 2: Single & Batch URL Ingestion */}
          <div
            id="ingestTabUrls"
            className={`${
              activeIngestTab === 'urls' ? '' : 'hidden '
            }rounded-2xl border border-line bg-canvas p-3 space-y-2.5`}
          >
            <div className="flex flex-col sm:flex-row gap-2">
              <input
                id="singleUrlInput"
                type="url"
                value={singleUrl}
                onChange={(e) => setSingleUrl(e.target.value)}
                placeholder="https://example.com/documentation-or-article"
                aria-label="Single URL to ingest"
                className="flex-1 px-3 py-2 rounded-xl text-xs font-mono bg-surface border border-line-strong focus:outline-none focus:border-accent"
              />
              <button
                id="ingestSingleUrlBtn"
                type="button"
                onClick={() => {
                  const val = singleUrl.trim();
                  if (!val) {
                    pushToast('Enter a URL to ingest', 'warn');
                    return;
                  }
                  setSingleUrl('');
                  void ingestUrlList([val]);
                }}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-accent hover:bg-accent-hover text-white transition-colors shrink-0"
              >
                Ingest URL
              </button>
            </div>
            <div>
              <label
                htmlFor="batchUrlsTextarea"
                className="block text-xs font-medium text-ink-muted mb-1"
              >
                Batch URL Queue (one URL per line)
              </label>
              <div className="flex flex-col sm:flex-row gap-2">
                <textarea
                  id="batchUrlsTextarea"
                  rows={2}
                  value={batchUrls}
                  onChange={(e) => setBatchUrls(e.target.value)}
                  placeholder={'https://docs.example.com/overview\nhttps://docs.example.com/security'}
                  className="flex-1 px-3 py-2 rounded-xl text-xs font-mono bg-surface border border-line-strong focus:outline-none focus:border-accent"
                />
                <button
                  id="ingestBatchUrlsBtn"
                  type="button"
                  onClick={() => {
                    const lines = batchUrls
                      .split(/\r?\n/)
                      .map((l) => l.trim())
                      .filter(Boolean);
                    if (!lines.length) {
                      pushToast('Paste one or more URLs into the batch queue', 'warn');
                      return;
                    }
                    setBatchUrls('');
                    void ingestUrlList(lines);
                  }}
                  className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-success hover:bg-success-hover text-white transition-colors shrink-0 self-end sm:self-stretch"
                >
                  Queue Batch
                </button>
              </div>
            </div>

          </div>
          {/* Tab 3: Raw Text / Markdown Paste Ingestion */}
          <div
            id="ingestTabRaw"
            className={`${
              activeIngestTab === 'raw' ? '' : 'hidden '
            }rounded-2xl border border-line bg-canvas p-3 space-y-2.5`}
          >
            <div className="flex flex-col sm:flex-row gap-2">
              <input
                id="rawTitleInput"
                type="text"
                value={rawTitle}
                onChange={(e) => setRawTitle(e.target.value)}
                placeholder="Source title (e.g., Architecture_Notes.md)"
                aria-label="Raw text source title"
                className="sm:w-64 px-3 py-1.5 rounded-xl text-xs bg-surface border border-line-strong focus:outline-none focus:border-accent"
              />
              <button
                id="ingestRawTextBtn"
                type="button"
                onClick={() => {
                  if (!rawText.trim()) {
                    pushToast('Paste text or markdown to ingest', 'warn');
                    return;
                  }
                  const titleCopy = rawTitle;
                  const textCopy = rawText;
                  setRawTitle('');
                  setRawText('');
                  void ingestRawText(titleCopy, textCopy);
                }}
                className="sm:ml-auto px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-accent hover:bg-accent-hover text-white transition-colors shrink-0"
              >
                Ingest Text / Markdown
              </button>
            </div>
            <textarea
              id="rawTextTextarea"
              rows={3}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              placeholder="Paste raw notes, markdown sections, table rows, or specifications to chunk and index…"
              aria-label="Raw text or markdown content"
              className="w-full px-3 py-2 rounded-xl text-xs bg-surface border border-line-strong focus:outline-none focus:border-accent"
            />

          {/* Ingestion Job Progress & Status Queue */}
          </div>
          <div id="uploadQueueList" className="space-y-2 max-h-44 overflow-y-auto pr-0.5">
            {uploadQueue.map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-line bg-canvas px-3 py-2 text-xs space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-mono text-xs font-semibold px-1.5 py-0.5 rounded bg-accent/12 text-accent shrink-0">
                      {item.format}
                    </span>
                    <span className="font-medium truncate">{item.name}</span>
                    <span className="text-xs text-ink-muted shrink-0">
                      {formatBytes(item.sizeBytes)}
                    </span>
                  </div>
                  <span
                    className={`font-mono text-xs shrink-0 ${
                      item.error ? 'text-rose-600' : 'text-success dark:text-teal-400'
                    }`}
                  >
                    {item.status}
                  </span>
                </div>
                <div className="w-full h-1.5 rounded-full bg-line overflow-hidden">
                  <div
                    className={`h-full transition-all duration-200 ${
                      item.error ? 'bg-rose-500' : 'bg-accent'
                    }`}
                    style={{ width: `${item.progress}%` }}
                  />
                </div>
              </div>
            ))}
        </div>
        </div>
      </section>
  );
}
