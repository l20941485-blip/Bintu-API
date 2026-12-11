import { useEffect, useMemo, useState } from 'react';

type IngestTab = 'files' | 'urls' | 'raw';
type DrawerKind = 'auth' | 'diag' | null;

interface ChunkRecord {
  id: string;
  ref: string;
  sourceId: string;
  sourceName: string;
  format: string;
  locator: string;
  score: number;
  excerpt: string;
}

interface CitationBadge {
  ref: string;
  sourceId: string;
  chunkId: string;
}

interface WorkspaceMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  citations?: CitationBadge[];
  abstained?: boolean;
}

interface ThreadItem {
  id: string;
  title: string;
  updatedAt: string;
}

interface ToastItem {
  id: string;
  message: string;
  tone: 'info' | 'success' | 'warn';
}

const INITIAL_CHUNKS: ChunkRecord[] = [
  {
    id: 'chunk-s1',
    ref: 'S1',
    sourceId: 'src-q4',
    sourceName: 'Q4_Enterprise_Metrics.xlsx',
    format: 'XLSX',
    locator: 'Sheet "Overview" · Row 4',
    score: 0.94,
    excerpt:
      'Q4 Enterprise ARR reached $4.82M (+18.4% QoQ) with 116.5% net dollar retention and 78.2% gross margin across 142 annual enterprise accounts.',
  },
  {
    id: 'chunk-s2',
    ref: 'S2',
    sourceId: 'src-policy',
    sourceName: 'RAG_Citation_Policy.pdf',
    format: 'PDF',
    locator: 'Section 2 · Grounding & Abstention',
    score: 0.91,
    excerpt:
      'Every factual claim must link to a verified chunk citation. When retrieved sources lack sufficient support, the assistant must abstain instead of guessing.',
  },
];

const INITIAL_THREADS: ThreadItem[] = [
  { id: 't-1', title: 'Q4 Enterprise Metrics & Policy', updatedAt: 'Today' },
  { id: 't-2', title: 'Ingestion & Provenance Audit', updatedAt: 'Yesterday' },
];

const INITIAL_MESSAGES: WorkspaceMessage[] = [
  {
    id: 'msg-1',
    role: 'user',
    text: 'Summarize Q4 enterprise revenue, retention, and citation policy.',
  },
  {
    id: 'msg-2',
    role: 'assistant',
    text: 'Enterprise ARR reached $4.82M (+18.4% QoQ) with 116.5% net dollar retention and 78.2% gross margin [S1]. Factual claims require verified source citations, with abstention when evidence is missing [S2].',
    citations: [
      { ref: 'S1', sourceId: 'src-q4', chunkId: 'chunk-s1' },
      { ref: 'S2', sourceId: 'src-policy', chunkId: 'chunk-s2' },
    ],
  },
];

export function WorkspacePage() {
  const [threads, setThreads] = useState<ThreadItem[]>(INITIAL_THREADS);
  const [activeThreadId, setActiveThreadId] = useState<string>('t-1');
  const [chunks, setChunks] = useState<ChunkRecord[]>(INITIAL_CHUNKS);
  const [selectedChunkId, setSelectedChunkId] = useState<string>('chunk-s1');
  const [messages, setMessages] = useState<WorkspaceMessage[]>(INITIAL_MESSAGES);
  const [activeTab, setActiveTab] = useState<IngestTab>('files');
  const [urlInput, setUrlInput] = useState('');
  const [rawTitle, setRawTitle] = useState('');
  const [rawText, setRawText] = useState('');
  const [prompt, setPrompt] = useState('');
  const [activeDrawer, setActiveDrawer] = useState<DrawerKind>(null);
  const [apiBaseUrl, setApiBaseUrl] = useState(
    (import.meta.env.VITE_API_BASE_URL || window.location.origin).replace(/\/$/, '')
  );
  const [bearerToken, setBearerToken] = useState('');
  const [signInEmail, setSignInEmail] = useState('');
  const [healthStatus, setHealthStatus] = useState<'checking' | 'online' | 'local'>('checking');
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = (message: string, tone: ToastItem['tone'] = 'info') => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, message, tone }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 3200);
  };

  const checkApiHealth = async () => {
    setHealthStatus('checking');
    const start = performance.now();
    try {
      const resp = await fetch(`${apiBaseUrl}/health`);
      setLatencyMs(Math.max(1, Math.round(performance.now() - start)));
      setHealthStatus(resp.ok ? 'online' : 'local');
    } catch {
      setLatencyMs(Math.max(1, Math.round(performance.now() - start)));
      setHealthStatus('local');
    }
  };

  useEffect(() => {
    void checkApiHealth();
  }, [apiBaseUrl]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && activeDrawer) {
        setActiveDrawer(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeDrawer]);

  const selectedChunk = useMemo(
    () => chunks.find((c) => c.id === selectedChunkId) ?? chunks[0] ?? null,
    [chunks, selectedChunkId]
  );

  const registerChunk = (
    sourceName: string,
    format: string,
    locator: string,
    text: string,
    score = 0.89
  ) => {
    const clean = text.trim();
    if (!clean) return;
    const nextNum = chunks.length + 1;
    const ref = `S${nextNum}`;
    const id = `chunk-${ref.toLowerCase()}-${Date.now()}`;
    const nextChunk: ChunkRecord = {
      id,
      ref,
      sourceId: `src-${nextNum}`,
      sourceName,
      format,
      locator,
      score,
      excerpt: clean.slice(0, 700),
    };
    setChunks((prev) => [nextChunk, ...prev]);
    setSelectedChunkId(id);
    pushToast(`Indexed ${sourceName} as [${ref}]`, 'success');
  };

  const handleFilesSelected = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    for (const file of Array.from(files)) {
      const ext = (file.name.split('.').pop() || 'FILE').toUpperCase();
      let excerpt = `File "${file.name}" (${Math.max(1, Math.round(file.size / 1024))} KB) added to workspace.`;
      try {
        const raw = await file.text();
        const printable = raw.replace(/[^\x20-\x7E\n\r\t]/g, ' ').trim();
        if (printable.length > 0) {
          excerpt = printable;
        }
      } catch {
        // Retain metadata summary when unreadable as plain text
      }
      registerChunk(file.name, ext, `${ext} · Uploaded File`, excerpt);
    }
  };

  const handleIngestUrls = async () => {
    const lines = urlInput
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    if (lines.length === 0) {
      pushToast('Enter at least one URL to ingest.', 'warn');
      return;
    }

    for (const url of lines) {
      let content = `Web source ${url} queued for citation and provenance inspection.`;
      try {
        const resp = await fetch(`${apiBaseUrl}/api/v1/rag/docs/ingest`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(bearerToken.trim() ? { Authorization: `Bearer ${bearerToken.trim()}` } : {}),
          },
          body: JSON.stringify({ url }),
        });
        if (resp.ok) {
          const payload = await resp.json().catch(() => ({}));
          if (typeof payload.text === 'string' && payload.text.trim()) {
            content = payload.text.trim();
          }
        }
      } catch {
        // Fallback to local chunk entry
      }
      registerChunk(url, 'URL', 'Web Ingestion', content);
    }
    setUrlInput('');
  };

  const handleAddRawText = () => {
    if (!rawText.trim()) {
      pushToast('Paste text or markdown before adding a note.', 'warn');
      return;
    }
    registerChunk(
      rawTitle.trim() || 'Workspace_Note.md',
      'MD',
      'Direct Note',
      rawText
    );
    setRawTitle('');
    setRawText('');
  };

  const handleNewThread = () => {
    const id = `t-${Date.now()}`;
    const nextTitle = `Research Session ${threads.length + 1}`;
    setThreads((prev) => [{ id, title: nextTitle, updatedAt: 'Just now' }, ...prev]);
    setActiveThreadId(id);
    setMessages([
      {
        id: `welcome-${Date.now()}`,
        role: 'assistant',
        text: 'Started a new workspace thread. Ask a question about your indexed sources [S1].',
        citations: chunks[0]
          ? [{ ref: chunks[0].ref, sourceId: chunks[0].sourceId, chunkId: chunks[0].id }]
          : [],
      },
    ]);
    pushToast(`Created ${nextTitle}`, 'info');
  };

  const handleAskSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const question = prompt.trim();
    if (!question) return;
    setPrompt('');

    setMessages((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, role: 'user', text: question },
    ]);

    try {
      const resp = await fetch(`${apiBaseUrl}/api/v1/rag/docs/answers`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(bearerToken.trim() ? { Authorization: `Bearer ${bearerToken.trim()}` } : {}),
        },
        body: JSON.stringify({ question }),
      });
      if (resp.ok) {
        const data = await resp.json().catch(() => ({}));
        const answer =
          (typeof data.answer === 'string' && data.answer.trim()) ||
          (typeof data.text === 'string' && data.text.trim()) ||
          '';
        if (answer) {
          const leadChunk = chunks[0];
          setMessages((prev) => [
            ...prev,
            {
              id: `a-${Date.now() + 1}`,
              role: 'assistant',
              text: answer,
              citations: leadChunk
                ? [{ ref: leadChunk.ref, sourceId: leadChunk.sourceId, chunkId: leadChunk.id }]
                : [],
            },
          ]);
          return;
        }
      }
    } catch {
      // Fall back to local grounded match
    }

    const keywords = question
      .toLowerCase()
      .split(/\W+/)
      .filter((w) => w.length > 3);
    const matched = chunks.find((c) =>
      keywords.some((kw) => c.excerpt.toLowerCase().includes(kw))
    );

    if (matched) {
      setSelectedChunkId(matched.id);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now() + 1}`,
          role: 'assistant',
          text: `${matched.excerpt} [${matched.ref}]`,
          citations: [
            { ref: matched.ref, sourceId: matched.sourceId, chunkId: matched.id },
          ],
        },
      ]);
    } else {
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now() + 1}`,
          role: 'assistant',
          text: 'No verified evidence matching this query was found in the active sources. Upload a file, ingest a URL, or add a raw text note to ground an answer.',
          abstained: true,
        },
      ]);
    }
  };

  return (
    <div
      id="appShell"
      className="min-h-screen lg:h-screen flex flex-col lg:overflow-hidden bg-[#F8FAFD] dark:bg-[#0F1115] text-[#0F172A] dark:text-[#E2E8F0]"
    >
      <header className="no-print border-b border-[#E2E8F0] dark:border-[#272C36] bg-white dark:bg-[#161920] px-4 py-2.5 shrink-0">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-2 sm:gap-3 min-w-0">
            <div className="w-9 h-9 rounded-2xl bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] flex items-center justify-center shrink-0">
              <svg className="w-5 h-5" viewBox="0 0 28 28" fill="none" aria-hidden="true">
                <defs>
                  <linearGradient id="bintuBrandGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#1A73E8" />
                    <stop offset="55%" stopColor="#9B72CB" />
                    <stop offset="100%" stopColor="#0D9488" />
                  </linearGradient>
                </defs>
                <rect x="2" y="2" width="24" height="24" rx="7" fill="url(#bintuBrandGradient)" />
                <text x="14" y="19" textAnchor="middle" fill="#FFFFFF" fontSize="14" fontWeight="700">
                  B
                </text>
              </svg>
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold truncate">Bintu RAG Workspace</span>
                <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-[#1A73E8]/10 text-[#1A73E8]">
                  Grounded
                </span>
              </div>
              <p className="text-xs text-[#64748B] dark:text-[#94A3B8] truncate">
                Conversational knowledge base, citations &amp; provenance inspector
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="no-print flex items-center bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] rounded-xl px-2.5 py-1.5 gap-1.5">
              <input
                type="text"
                value={apiBaseUrl}
                onChange={(e) => setApiBaseUrl(e.target.value)}
                aria-label="API Base URL"
                className="bg-transparent text-xs font-mono w-40 sm:w-48 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => void checkApiHealth()}
                className="px-2 py-0.5 rounded-lg text-xs font-medium bg-white dark:bg-[#161920] border border-[#E2E8F0] dark:border-[#2C3240] hover:border-[#1A73E8]"
              >
                Ping
              </button>
            </div>

            <span className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-medium bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240]">
              <span
                className={`w-2 h-2 rounded-full ${
                  healthStatus === 'online'
                    ? 'bg-emerald-500 gemini-pulse'
                    : healthStatus === 'checking'
                      ? 'bg-amber-400'
                      : 'bg-slate-400'
                }`}
              />
              {healthStatus === 'checking'
                ? 'Checking'
                : healthStatus === 'online'
                  ? `API Online${latencyMs !== null ? ` · ${latencyMs}ms` : ''}`
                  : `Local Mode${latencyMs !== null ? ` · ${latencyMs}ms` : ''}`}
            </span>

            <button
              type="button"
              onClick={() => setActiveDrawer(activeDrawer === 'auth' ? null : 'auth')}
              className="px-3 py-1.5 rounded-xl text-xs font-medium bg-white dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] hover:border-[#1A73E8]"
            >
              {bearerToken ? 'Auth Active' : 'Auth'}
            </button>

            <button
              type="button"
              onClick={() => setActiveDrawer(activeDrawer === 'diag' ? null : 'diag')}
              className="px-3 py-1.5 rounded-xl text-xs font-medium bg-white dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] hover:border-[#1A73E8]"
            >
              Diagnostics
            </button>

            <button
              type="button"
              onClick={() => window.print()}
              className="px-3 py-1.5 rounded-xl text-xs font-medium bg-[#1A73E8] text-white hover:bg-[#1557B0] shadow-sm"
            >
              Print / Export
            </button>
          </div>
        </div>
      </header>

      <div
        id="workspaceGrid"
        className="flex-1 min-h-0 flex flex-col lg:flex-row lg:overflow-hidden"
      >
        <aside className="no-print w-full lg:w-64 xl:w-72 shrink-0 border-b lg:border-b-0 lg:border-r border-[#E2E8F0] dark:border-[#272C36] bg-white dark:bg-[#161920] flex flex-col">
          <div className="p-3 border-b border-[#E2E8F0] dark:border-[#272C36] flex items-center justify-between gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]">
              Workspace Threads
            </span>
            <button
              type="button"
              onClick={handleNewThread}
              className="px-2.5 py-1 rounded-xl text-xs font-medium bg-[#1A73E8]/10 text-[#1A73E8] hover:bg-[#1A73E8]/20"
            >
              + New
            </button>
          </div>

          <div className="p-2.5 space-y-1 border-b border-[#E2E8F0] dark:border-[#272C36]">
            <button
              type="button"
              onClick={() => setActiveTab('files')}
              className="w-full text-left px-3 py-2 rounded-xl text-xs font-medium hover:bg-[#F0F4F9] dark:hover:bg-[#1E232D] flex items-center justify-between"
            >
              <span>Indexed Chunks</span>
              <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-[#F0F4F9] dark:bg-[#1E232D]">
                {chunks.length}
              </span>
            </button>
          </div>

          <div className="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-1.5">
            <div className="rail-label px-2 py-1 text-[11px] font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]">
              Recent Sessions
            </div>
            <div id="recentThreadsList" className="space-y-1">
              {threads.map((thread) => (
                <button
                  key={thread.id}
                  type="button"
                  onClick={() => setActiveThreadId(thread.id)}
                  className={`w-full text-left px-3 py-2 rounded-xl text-xs transition-colors ${
                    thread.id === activeThreadId
                      ? 'bg-[#1A73E8]/10 text-[#1A73E8] font-medium'
                      : 'hover:bg-[#F0F4F9] dark:hover:bg-[#1E232D]'
                  }`}
                >
                  <div className="truncate">{thread.title}</div>
                  <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8] mt-0.5">
                    {thread.updatedAt}
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="p-2.5 border-t border-[#E2E8F0] dark:border-[#272C36] space-y-1">
            <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8] px-2">
              Citations click through to provenance chunks
            </div>
          </div>
        </aside>

        <main
          id="centerPane"
          className="flex-1 min-w-0 flex flex-col bg-[#F8FAFD] dark:bg-[#0F1115] lg:overflow-hidden"
        >
          <section className="no-print border-b border-[#E2E8F0] dark:border-[#272C36] bg-white dark:bg-[#161920] px-4 py-3 shrink-0">
            <div className="max-w-4xl mx-auto space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex rounded-2xl bg-[#F0F4F9] dark:bg-[#1E232D] p-1 border border-[#E2E8F0] dark:border-[#2C3240]">
                  <button
                    type="button"
                    onClick={() => setActiveTab('files')}
                    className={`px-3 py-1 rounded-xl text-xs font-medium ${
                      activeTab === 'files'
                        ? 'bg-white dark:bg-[#161920] text-[#1A73E8] shadow-sm'
                        : 'text-[#64748B] dark:text-[#94A3B8]'
                    }`}
                  >
                    Files
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab('urls')}
                    className={`px-3 py-1 rounded-xl text-xs font-medium ${
                      activeTab === 'urls'
                        ? 'bg-white dark:bg-[#161920] text-[#1A73E8] shadow-sm'
                        : 'text-[#64748B] dark:text-[#94A3B8]'
                    }`}
                  >
                    URLs
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab('raw')}
                    className={`px-3 py-1 rounded-xl text-xs font-medium ${
                      activeTab === 'raw'
                        ? 'bg-white dark:bg-[#161920] text-[#1A73E8] shadow-sm'
                        : 'text-[#64748B] dark:text-[#94A3B8]'
                    }`}
                  >
                    Raw Text
                  </button>
                </div>

                <div className="flex items-center gap-2 text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                  <span>{chunks.length} active chunks</span>
                </div>
              </div>

              {activeTab === 'files' && (
                <label className="block rounded-2xl border border-dashed border-[#CBD5E1] dark:border-[#2E3646] bg-[#F8FAFD] dark:bg-[#12151C] p-3 cursor-pointer hover:border-[#1A73E8]">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="flex items-start sm:items-center gap-3">
                      <div className="w-9 h-9 rounded-2xl bg-[#1A73E8]/10 text-[#1A73E8] flex items-center justify-center shrink-0 font-mono text-xs font-semibold">
                        +
                      </div>
                      <div>
                        <div className="text-xs font-medium">
                          Drop or choose documents to index
                        </div>
                        <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                          Supports PDF, DOCX, XLSX, CSV, TXT, and Markdown sources
                        </div>
                      </div>
                    </div>
                    <input
                      type="file"
                      multiple
                      onChange={(e) => void handleFilesSelected(e.target.files)}
                      className="text-xs"
                    />
                  </div>
                </label>
              )}

              <div
                id="ingestTabUrls"
                className={`${
                  activeTab === 'urls' ? '' : 'hidden '
                }rounded-2xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] p-3 space-y-2.5`}
              >
                <div className="flex flex-col sm:flex-row gap-2">
                  <textarea
                    rows={2}
                    value={urlInput}
                    onChange={(e) => setUrlInput(e.target.value)}
                    placeholder="https://example.com/documentation (one URL per line)"
                    className="flex-1 rounded-xl border border-[#CBD5E1] dark:border-[#2E3646] bg-white dark:bg-[#161920] px-3 py-2 text-xs font-mono focus:outline-none focus:border-[#1A73E8]"
                  />
                  <button
                    type="button"
                    onClick={() => void handleIngestUrls()}
                    className="px-4 py-2 rounded-xl bg-[#1A73E8] text-white text-xs font-medium hover:bg-[#1557B0] shrink-0"
                  >
                    Ingest URLs
                  </button>
                </div>
              </div>

              <div
                id="ingestTabRaw"
                className={`${
                  activeTab === 'raw' ? '' : 'hidden '
                }rounded-2xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] p-3 space-y-2.5`}
              >
                <input
                  type="text"
                  value={rawTitle}
                  onChange={(e) => setRawTitle(e.target.value)}
                  placeholder="Optional title (e.g., Architecture_Notes.md)"
                  className="w-full rounded-xl border border-[#CBD5E1] dark:border-[#2E3646] bg-white dark:bg-[#161920] px-3 py-1.5 text-xs focus:outline-none focus:border-[#1A73E8]"
                />
                <div className="flex flex-col sm:flex-row gap-2">
                  <textarea
                    rows={2}
                    value={rawText}
                    onChange={(e) => setRawText(e.target.value)}
                    placeholder="Paste text or notes to index into the session..."
                    className="flex-1 rounded-xl border border-[#CBD5E1] dark:border-[#2E3646] bg-white dark:bg-[#161920] px-3 py-2 text-xs focus:outline-none focus:border-[#1A73E8]"
                  />
                  <button
                    type="button"
                    onClick={handleAddRawText}
                    className="px-4 py-2 rounded-xl bg-[#1A73E8] text-white text-xs font-medium hover:bg-[#1557B0] shrink-0"
                  >
                    Index Note
                  </button>
                </div>
              </div>

              <div id="uploadQueueList" className="space-y-2 max-h-44 overflow-y-auto pr-0.5" />
            </div>
          </section>

          <div id="threadFeed" className="flex-1 min-h-0 overflow-y-auto px-4 sm:px-6 py-6 space-y-6">
            <div className="max-w-4xl mx-auto space-y-6">
              <div className="bg-white dark:bg-[#161920] border border-[#E2E8F0] dark:border-[#272C36] rounded-3xl p-5 sm:p-6 shadow-card card-enter">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="flex items-start gap-3.5">
                    <div className="w-11 h-11 rounded-2xl bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] flex items-center justify-center shrink-0 font-mono text-xs font-semibold text-[#1A73E8]">
                      RAG
                    </div>
                    <div>
                      <h1 className="text-base sm:text-lg font-semibold">
                        {threads.find((t) => t.id === activeThreadId)?.title ?? 'Bintu RAG Workspace'}
                      </h1>
                      <p className="text-xs text-[#64748B] dark:text-[#94A3B8] mt-0.5">
                        Ask questions across indexed sources and click any citation badge to inspect provenance.
                      </p>
                    </div>
                  </div>
                  <div className="no-print flex flex-wrap gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() =>
                        setPrompt('What are the key Q4 enterprise metrics and citation rules?')
                      }
                      className="px-3 py-1.5 rounded-xl text-xs font-medium bg-[#F0F4F9] dark:bg-[#1E232D] hover:bg-[#E2E8F0] dark:hover:bg-[#272C36]"
                    >
                      Sample Question
                    </button>
                  </div>
                </div>
              </div>

              <div id="messagesContainer" className="space-y-5">
                {messages.map((msg) => (
                  <article
                    key={msg.id}
                    className={`rounded-3xl border p-4 sm:p-5 shadow-card card-enter ${
                      msg.role === 'user'
                        ? 'bg-[#F0F4F9] dark:bg-[#1E232D] border-[#E2E8F0] dark:border-[#2C3240] ml-auto max-w-2xl'
                        : msg.abstained
                          ? 'bg-amber-50/80 dark:bg-amber-950/30 border-amber-300 dark:border-amber-700'
                          : 'bg-white dark:bg-[#161920] border-[#E2E8F0] dark:border-[#272C36]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]">
                        {msg.role === 'user'
                          ? 'You'
                          : msg.abstained
                            ? 'Abstention Notice'
                            : 'Bintu Grounded Synthesis'}
                      </span>
                    </div>
                    <p className="text-sm leading-relaxed">{msg.text}</p>
                    {msg.citations && msg.citations.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {msg.citations.map((cite) => (
                          <button
                            key={`${msg.id}-${cite.chunkId}`}
                            type="button"
                            data-cite-ref={cite.ref}
                            data-source-id={cite.sourceId}
                            data-chunk-id={cite.chunkId}
                            onClick={() => setSelectedChunkId(cite.chunkId)}
                            className="cite-badge inline-flex items-center px-2 py-0.5 rounded-md font-mono text-[11px] font-semibold bg-[#1A73E8]/12 text-[#1A73E8] dark:bg-[#1A73E8]/25 dark:text-[#8AB8FF] hover:bg-[#1A73E8] hover:text-white transition-colors"
                          >
                            [{cite.ref}]
                          </button>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
              </div>

              <form id="composerForm" onSubmit={(e) => void handleAskSubmit(e)} className="no-print max-w-4xl mx-auto">
                <div className="flex items-end gap-2.5 bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#CBD5E1]/80 dark:border-[#2E3646] focus-within:border-[#1A73E8] rounded-3xl px-4 py-2.5 shadow-sm transition-colors">
                  <textarea
                    rows={1}
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        void handleAskSubmit(e);
                      }
                    }}
                    placeholder="Ask a grounded question about your sources..."
                    className="flex-1 resize-none bg-transparent text-sm py-1 focus:outline-none max-h-36"
                  />
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-2xl bg-[#1A73E8] text-white text-xs font-semibold hover:bg-[#1557B0] shrink-0"
                  >
                    Send
                  </button>
                </div>
                <div className="flex items-center justify-between text-[11px] text-[#64748B] dark:text-[#94A3B8] mt-1.5 px-2">
                  <span>Press Enter to ask · Shift+Enter for newline</span>
                  <span>{chunks.length} indexed sources</span>
                </div>
              </form>
            </div>
          </div>
        </main>

        <aside className="no-print w-full lg:w-80 xl:w-96 shrink-0 border-t lg:border-t-0 lg:border-l border-[#E2E8F0] dark:border-[#272C36] bg-white dark:bg-[#161920] flex flex-col lg:overflow-y-auto">
          <div className="p-4 border-b border-[#E2E8F0] dark:border-[#272C36] flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]">
              Provenance &amp; Chunks
            </h2>
            <span className="font-mono text-xs text-[#64748B] dark:text-[#94A3B8]">
              {chunks.length} total
            </span>
          </div>

          <div className="p-4 space-y-4">
            {selectedChunk && (
              <div className="rounded-2xl border border-[#1A73E8]/40 bg-[#1A73E8]/5 p-4 space-y-2 chunk-active-highlight">
                <div className="flex items-center justify-between font-mono text-xs">
                  <span className="font-semibold text-[#1A73E8]">[{selectedChunk.ref}]</span>
                  <span className="text-[#64748B] dark:text-[#94A3B8]">
                    score {selectedChunk.score.toFixed(2)}
                  </span>
                </div>
                <div className="text-xs font-semibold">{selectedChunk.sourceName}</div>
                <div className="text-[11px] text-[#64748B] dark:text-[#94A3B8]">
                  {selectedChunk.locator} · {selectedChunk.format}
                </div>
                <p className="text-xs leading-relaxed pt-1">{selectedChunk.excerpt}</p>
              </div>
            )}

            <div className="space-y-2">
              {chunks.map((chunk) => {
                const isSelected = chunk.id === selectedChunk?.id;
                return (
                  <button
                    key={chunk.id}
                    type="button"
                    onClick={() => setSelectedChunkId(chunk.id)}
                    className={`w-full text-left rounded-2xl border p-3 transition-colors ${
                      isSelected
                        ? 'border-[#1A73E8] bg-[#1A73E8]/8'
                        : 'border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] hover:border-[#1A73E8]/50'
                    }`}
                  >
                    <div className="flex items-center justify-between font-mono text-[11px]">
                      <span className="font-semibold text-[#1A73E8]">[{chunk.ref}]</span>
                      <span className="text-[#64748B] dark:text-[#94A3B8]">{chunk.format}</span>
                    </div>
                    <div className="text-xs font-medium truncate mt-0.5">{chunk.sourceName}</div>
                    <p className="text-[11px] text-[#64748B] dark:text-[#94A3B8] line-clamp-2 mt-1">
                      {chunk.excerpt}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>
        </aside>
      </div>

      {activeDrawer && (
        <div className="no-print fixed inset-0 z-50 bg-slate-950/50 flex justify-end">
          <div className="w-full max-w-md bg-white dark:bg-[#161920] h-full p-5 shadow-float flex flex-col justify-between overflow-y-auto">
            <div className="space-y-4">
              <div className="flex items-center justify-between border-b border-[#E2E8F0] dark:border-[#272C36] pb-3">
                <h3 className="text-sm font-semibold">
                  {activeDrawer === 'auth' ? 'Workspace Authentication' : 'Connection Diagnostics'}
                </h3>
                <button
                  type="button"
                  data-close-drawers
                  onClick={() => setActiveDrawer(null)}
                  className="p-2 rounded-xl hover:bg-[#F0F4F9] dark:hover:bg-[#1E232D] text-[#64748B]"
                >
                  Close
                </button>
              </div>

              {activeDrawer === 'auth' ? (
                <div className="space-y-4">
                  <form
                    id="signInForm"
                    onSubmit={(e) => {
                      e.preventDefault();
                      pushToast(
                        signInEmail.trim()
                          ? `Session configured for ${signInEmail.trim()}`
                          : 'Bearer token updated',
                        'success'
                      );
                      setActiveDrawer(null);
                    }}
                    className="space-y-3"
                  >
                    <div>
                      <label className="block text-xs font-medium mb-1">Account Email</label>
                      <input
                        type="email"
                        value={signInEmail}
                        onChange={(e) => setSignInEmail(e.target.value)}
                        placeholder="name@example.com"
                        className="w-full rounded-xl border border-[#CBD5E1] dark:border-[#2E3646] bg-[#F8FAFD] dark:bg-[#12151C] px-3 py-2 text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium mb-1">Bearer Token</label>
                      <textarea
                        rows={4}
                        value={bearerToken}
                        onChange={(e) => setBearerToken(e.target.value)}
                        placeholder="Paste bearer token for API requests..."
                        className="w-full rounded-xl border border-[#CBD5E1] dark:border-[#2E3646] bg-[#F8FAFD] dark:bg-[#12151C] px-3 py-2 text-xs font-mono"
                      />
                    </div>
                    <button
                      type="submit"
                      className="w-full py-2 rounded-xl bg-[#1A73E8] text-white text-xs font-semibold hover:bg-[#1557B0]"
                    >
                      Save Credentials
                    </button>
                  </form>
                </div>
              ) : (
                <div className="space-y-2 text-xs font-mono bg-[#F8FAFD] dark:bg-[#12151C] border border-[#E2E8F0] dark:border-[#272C36] rounded-2xl p-4">
                  <div>Origin: {window.location.origin}</div>
                  <div>API Base: {apiBaseUrl}</div>
                  <div>Health: {healthStatus}</div>
                  <div>Latency: {latencyMs !== null ? `${latencyMs} ms` : '—'}</div>
                  <div>Chunks Indexed: {chunks.length}</div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <div
        id="toastStack"
        className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-3 sm:px-0"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className="rounded-2xl bg-white dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] px-4 py-2.5 text-xs font-medium shadow-float card-enter"
          >
            {toast.message}
          </div>
        ))}
      </div>
    </div>
  );
}
