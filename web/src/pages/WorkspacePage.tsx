import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { queryClient } from '../lib/queryClient';
import { supabase } from '../lib/supabase';

type IngestTab = 'files' | 'urls' | 'raw';
type DrawerKind = 'auth' | 'diag' | null;
type AuthMode = 'signin' | 'signup';

interface ChunkItem {
  id: string;
  locator: string;
  score: number;
  text: string;
}

interface SourceRecord {
  id: string;
  name: string;
  url?: string;
  kind: 'file' | 'url' | 'raw';
  format: string;
  sizeBytes: number;
  rawText: string;
  uploadedAt: string;
  chunks: ChunkItem[];
}

interface CitationItem {
  ref: string;
  sourceId: string;
  chunkId: string;
  docName: string;
  format: string;
  locator: string;
  score: number;
  excerpt: string;
}

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text?: string;
  answer?: string;
  abstained?: boolean;
  confidence?: string;
  citations?: CitationItem[];
}

interface ThreadRecord {
  id: string;
  title: string;
  updatedLabel: string;
  messages: ChatMessage[];
}

interface UploadQueueItem {
  id: string;
  name: string;
  format: string;
  sizeBytes: number;
  progress: number;
  status: string;
  error: boolean;
}

interface ToastMessage {
  id: string;
  text: string;
  tone: 'info' | 'success' | 'warn' | 'error';
}

interface DiagnosticsState {
  connected: boolean;
  healthStatus: string;
  preflightStatus: string;
  supabaseStatus: string;
  rttMs: number | null;
  logs: string[];
}

const SUPABASE_AUTH_HEALTH_URL = 'https://pqrrhavicbcvgaubayqi.supabase.co/auth/v1/health';

const STORAGE_KEYS = {
  leftCollapsed: 'bintu_rag_left_collapsed',
  rightCollapsed: 'bintu_rag_right_collapsed',
  theme: 'bintu_rag_theme',
  apiBase: 'bintu_rag_api_base',
  token: 'bintu_rag_bearer_token',
  userEmail: 'bintu_rag_user_email',
  threads: 'bintu_rag_threads_v1',
  activeThreadId: 'bintu_rag_active_thread_v1',
};

const LOOPBACK_HOST_RE = /^https?:\/\/(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?$/i;

function resolveDefaultApiBase(): string {
  const envBase = import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, '');
  if (envBase) {
    return envBase;
  }
  if (typeof window !== 'undefined' && window.location?.origin) {
    const origin = window.location.origin.replace(/\/+$/, '');
    if (!LOOPBACK_HOST_RE.test(origin)) {
      return origin;
    }
  }
  return 'http://127.0.0.1:8000';
}

function resolveInitialApiBase(): string {
  const fallback = resolveDefaultApiBase();
  try {
    const stored = localStorage.getItem(STORAGE_KEYS.apiBase)?.trim().replace(/\/+$/, '');
    if (!stored) {
      return fallback;
    }
    if (
      typeof window !== 'undefined' &&
      window.location?.origin &&
      !LOOPBACK_HOST_RE.test(window.location.origin) &&
      LOOPBACK_HOST_RE.test(stored)
    ) {
      localStorage.removeItem(STORAGE_KEYS.apiBase);
      return fallback;
    }
    return stored;
  } catch {
    return fallback;
  }
}

const SUPPORTED_EXTENSIONS = new Set([
  'pdf',
  'doc',
  'docx',
  'csv',
  'tsv',
  'xls',
  'xlsx',
  'ods',
  'txt',
  'md',
]);

async function fetchWithTimeout(
  url: string,
  options: RequestInit = {},
  timeoutMs = 8000
): Promise<Response> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    window.clearTimeout(timer);
  }
}

function createSampleSources(): SourceRecord[] {
  return [
    {
      id: 'src-q4-metrics',
      name: 'Q4_Enterprise_Metrics.xlsx',
      kind: 'file',
      format: 'XLSX',
      sizeBytes: 48200,
      rawText:
        'Q4 Enterprise ARR reached $4.82M (+18.4% QoQ), with net dollar retention at 116.5% and gross margin at 78.2% across 142 active workspace accounts. Median retrieval + synthesis p50 latency in Q4 measured 410 ms with p95 at 1,180 ms; abstention precision on out-of-corpus queries was 98.1%.',
      uploadedAt: 'Indexed · Sample',
      chunks: [
        {
          id: 'chk-q4-1',
          locator: 'Sheet: Revenue_Summary · Rows 1–6',
          score: 0.94,
          text: 'Q4 Enterprise ARR reached $4.82M (+18.4% QoQ), with net dollar retention at 116.5% and gross margin at 78.2% across 142 active workspace accounts.',
        },
        {
          id: 'chk-q4-2',
          locator: 'Sheet: Latency_SLO · Rows 1–5',
          score: 0.89,
          text: 'Median retrieval + synthesis p50 latency in Q4 measured 410 ms with p95 at 1,180 ms; abstention precision on out-of-corpus queries was 98.1%.',
        },
      ],
    },
    {
      id: 'src-security-policy',
      name: 'Data_Governance_&_Retention_Policy.pdf',
      kind: 'file',
      format: 'PDF',
      sizeBytes: 192400,
      rawText:
        'Assistant responses must cite verified source chunks for factual claims. When retrieved evidence does not contain sufficient support, the system must abstain clearly. Bearer session tokens are transmitted over HTTPS/TLS in the Authorization header and scoped strictly to authenticated workspace endpoints.',
      uploadedAt: 'Indexed · Sample',
      chunks: [
        {
          id: 'chk-sec-1',
          locator: 'Page 2 · Section 2.1 Grounding Rule',
          score: 0.92,
          text: 'Assistant responses must cite verified source chunks for factual claims. When retrieved evidence does not contain sufficient support, the system must abstain clearly.',
        },
        {
          id: 'chk-sec-2',
          locator: 'Page 4 · Section 4.3 Token Handling',
          score: 0.86,
          text: 'Bearer session tokens are transmitted over HTTPS/TLS in the Authorization header and scoped strictly to authenticated workspace endpoints.',
        },
      ],
    },
  ];
}

function createDefaultThreads(): ThreadRecord[] {
  return [
    {
      id: 'thread-1',
      title: 'Q4 metrics & grounding policy',
      updatedLabel: 'Today',
      messages: [
        {
          id: 'msg-u1',
          role: 'user',
          text: 'Summarize the Q4 revenue and retention figures from the uploaded spreadsheet and policy PDF.',
        },
        {
          id: 'msg-a1',
          role: 'assistant',
          abstained: false,
          confidence: 'High Grounding',
          answer:
            'In Q4, Enterprise ARR reached $4.82M (+18.4% QoQ) with 116.5% net dollar retention and 78.2% gross margin [S1]. Grounded responses are required to cite verified chunks and abstain when supporting evidence is absent [S2].',
          citations: [
            {
              ref: 'S1',
              sourceId: 'src-q4-metrics',
              chunkId: 'chk-q4-1',
              docName: 'Q4_Enterprise_Metrics.xlsx',
              format: 'XLSX',
              locator: 'Sheet: Revenue_Summary · Rows 1–6',
              score: 0.94,
              excerpt:
                'Q4 Enterprise ARR reached $4.82M (+18.4% QoQ), with net dollar retention at 116.5% and gross margin at 78.2% across 142 active workspace accounts.',
            },
            {
              ref: 'S2',
              sourceId: 'src-security-policy',
              chunkId: 'chk-sec-1',
              docName: 'Data_Governance_&_Retention_Policy.pdf',
              format: 'PDF',
              locator: 'Page 2 · Section 2.1 Grounding Rule',
              score: 0.92,
              excerpt:
                'Assistant responses must cite verified source chunks for factual claims. When retrieved evidence does not contain sufficient support, the system must abstain clearly.',
            },
          ],
        },
      ],
    },
    {
      id: 'thread-2',
      title: 'Abstention check: subprocessor SLA',
      updatedLabel: 'Yesterday',
      messages: [
        {
          id: 'msg-u2',
          role: 'user',
          text: 'What is the exact SLA penalty for third-party subprocessor outages outside our indexed files?',
        },
        {
          id: 'msg-a2',
          role: 'assistant',
          abstained: true,
          confidence: 'Abstained · Insufficient Evidence',
          answer:
            'I do not have enough verified evidence in the currently indexed documents or spreadsheets to state a specific SLA credit or penalty for third-party subprocessor outages. Upload or ingest the relevant contract or SLA schedule to ground an answer.',
          citations: [],
        },
      ],
    },
  ];
}

function loadThreadsFromStorage(): ThreadRecord[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEYS.threads);
    if (!raw) return createDefaultThreads();
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) && parsed.length ? parsed : createDefaultThreads();
  } catch {
    return createDefaultThreads();
  }
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const idx = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  return `${(bytes / Math.pow(1024, idx)).toFixed(idx === 0 ? 0 : 1)} ${units[idx]}`;
}

function detectFormat(fileName: string): string {
  const parts = (fileName || '').toLowerCase().split('.');
  const ext = parts.length > 1 ? parts.pop() || '' : '';
  return SUPPORTED_EXTENSIONS.has(ext) ? ext.toUpperCase() : (ext || 'FILE').toUpperCase();
}

function chunkTextSegments(
  text: string,
  docName: string,
  format: string,
  locatorPrefix = 'Segment'
): ChunkItem[] {
  const cleaned = String(text || '').replace(/\s+/g, ' ').trim();
  if (!cleaned) {
    return [
      {
        id: `chk-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        locator: `${locatorPrefix} 1 · ${format}`,
        score: 0.78,
        text: `Indexed source "${docName}" (${format}). Ready for semantic retrieval and provenance inspection.`,
      },
    ];
  }
  const maxLen = 420;
  const chunks: ChunkItem[] = [];
  let idx = 0;
  let part = 1;
  while (idx < cleaned.length) {
    let end = Math.min(idx + maxLen, cleaned.length);
    if (end < cleaned.length) {
      const spaceIdx = cleaned.lastIndexOf(' ', end);
      if (spaceIdx > idx + 140) end = spaceIdx;
    }
    const slice = cleaned.slice(idx, end).trim();
    if (slice) {
      chunks.push({
        id: `chk-${Date.now()}-${part}-${Math.random().toString(36).slice(2, 6)}`,
        locator: `${locatorPrefix} ${part} · ${format}`,
        score: Number((0.91 - Math.min(part - 1, 5) * 0.03).toFixed(2)),
        text: slice,
      });
      part += 1;
    }
    idx = end;
  }
  return chunks;
}

function htmlToReadableText(htmlString: string): string {
  try {
    const parser = new DOMParser();
    const doc = parser.parseFromString(htmlString, 'text/html');
    doc.querySelectorAll('script, style, noscript, svg').forEach((n) => n.remove());
    return (doc.body?.textContent || '').replace(/\s+/g, ' ').trim();
  } catch {
    return String(htmlString || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  }
}

async function parseFileToChunks(file: File): Promise<ChunkItem[]> {
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  const fmt = detectFormat(file.name);
  const win = window as unknown as {
    XLSX?: {
      read: (buf: ArrayBuffer, opts: { type: 'array' }) => {
        SheetNames: string[];
        Sheets: Record<string, unknown>;
      };
      utils: {
        sheet_to_json: (sheet: unknown, opts: { header: number; defval: string }) => unknown[][];
      };
    };
    JSZip?: {
      loadAsync: (buf: ArrayBuffer) => Promise<{
        file: (path: string) => { async: (type: 'string') => Promise<string> } | null;
      }>;
    };
  };

  if (['xlsx', 'xls', 'ods', 'csv', 'tsv'].includes(ext) && win.XLSX) {
    try {
      const buf = await file.arrayBuffer();
      const wb = win.XLSX.read(buf, { type: 'array' });
      const chunks: ChunkItem[] = [];
      (wb.SheetNames || []).forEach((sheetName, sIdx) => {
        const rows = win.XLSX!.utils.sheet_to_json(wb.Sheets[sheetName], {
          header: 1,
          defval: '',
        });
        const nonEmpty = rows
          .map((r) =>
            (r || [])
              .map((c) => String(c ?? '').trim())
              .filter(Boolean)
              .join(' | ')
          )
          .filter(Boolean);
        if (nonEmpty.length) {
          chunks.push(
            ...chunkTextSegments(nonEmpty.join(' ; '), file.name, fmt, `Sheet "${sheetName}" · Block`)
          );
        } else {
          chunks.push({
            id: `chk-${Date.now()}-${sIdx}-${Math.random().toString(36).slice(2, 6)}`,
            locator: `Sheet "${sheetName}" · Empty`,
            score: 0.72,
            text: `Empty or header-only worksheet "${sheetName}" in ${file.name}.`,
          });
        }
      });
      if (chunks.length) return chunks;
    } catch {
      // Fallback to text extraction
    }
  }

  if (ext === 'docx' && win.JSZip) {
    try {
      const buf = await file.arrayBuffer();
      const zip = await win.JSZip.loadAsync(buf);
      const docXml = await zip.file('word/document.xml')?.async('string');
      if (docXml) {
        return chunkTextSegments(docXml.replace(/<[^>]+>/g, ' '), file.name, fmt, 'Paragraph');
      }
    } catch {
      // Fallback to text extraction
    }
  }

  if (ext === 'pdf') {
    try {
      const buf = await file.arrayBuffer();
      const raw = new TextDecoder('latin1').decode(buf);
      const parenTexts = [...raw.matchAll(/\(([^()\\]{3,240})\)/g)]
        .map((m) => m[1])
        .filter((s) => /[A-Za-z0-9]{3,}/.test(s) && !/PDF-|obj|endobj|stream/i.test(s));
      if (parenTexts.length > 0) {
        return chunkTextSegments(parenTexts.join(' '), file.name, fmt, 'Page Stream');
      }
    } catch {
      // Fallback
    }
  }

  try {
    const text = await file.text();
    return chunkTextSegments(text.replace(/[^\x20-\x7E\n\r\t]/g, ' '), file.name, fmt, 'Section');
  } catch {
    return chunkTextSegments('', file.name, fmt, 'Section');
  }
}

function BrandMark({ className = 'w-5 h-5' }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="bintuBrandGradient" x1="10%" y1="6%" x2="92%" y2="94%">
          <stop offset="0%" stopColor="#1A73E8" />
          <stop offset="52%" stopColor="#9B72CB" />
          <stop offset="100%" stopColor="#0D9488" />
        </linearGradient>
      </defs>
      <path
        fill="url(#bintuBrandGradient)"
        fillRule="evenodd"
        clipRule="evenodd"
        d="M6.2 4.2H15.9C19.95 4.2 22.55 6.42 22.55 9.65C22.55 11.5 21.52 12.92 19.88 13.62C21.95 14.28 23.2 15.95 23.2 18.25C23.2 21.72 20.22 23.6 15.85 23.6H6.2V4.2ZM10.3 7.8V12.15H15.35C17.48 12.15 18.65 11.24 18.65 9.95C18.65 8.66 17.48 7.8 15.35 7.8H10.3ZM10.3 15.45V20.0H15.65C17.92 20.0 19.15 19.06 19.15 17.7C19.15 16.34 17.92 15.45 15.65 15.45H10.3Z"
      />
      <circle cx="23.4" cy="5.8" r="1.75" fill="url(#bintuBrandGradient)" />
    </svg>
  );
}

function renderFormattedAnswer(
  text: string,
  citations: CitationItem[],
  onSelectCitation: (sourceId: string, chunkId: string) => void
) {
  if (!citations.length) return text;
  const refMap = new Map(citations.map((c) => [c.ref, c]));
  const parts = text.split(/(\[[A-Za-z0-9_-]+\])/g);
  return parts.map((part, idx) => {
    const match = part.match(/^\[([A-Za-z0-9_-]+)\]$/);
    if (match) {
      const refCode = match[1];
      const cite = refMap.get(refCode);
      if (cite) {
        return (
          <button
            key={`${refCode}-${idx}`}
            type="button"
            data-cite-ref={cite.ref}
            data-source-id={cite.sourceId}
            data-chunk-id={cite.chunkId}
            onClick={() => onSelectCitation(cite.sourceId, cite.chunkId)}
            className="cite-badge inline-flex items-center px-1.5 py-0.5 mx-0.5 rounded-md font-mono text-xs font-semibold bg-[#1A73E8]/12 text-[#1A73E8] dark:bg-[#1A73E8]/25 dark:text-[#8AB8FF] hover:bg-[#1A73E8] hover:text-white transition-colors cursor-pointer"
          >
            [{cite.ref}]
          </button>
        );
      }
    }
    return <span key={idx}>{part}</span>;
  });
}

export function WorkspacePage() {
  const [leftCollapsed, setLeftCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEYS.leftCollapsed) === 'true';
    } catch {
      return false;
    }
  });
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [rightCollapsed, setRightCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(STORAGE_KEYS.rightCollapsed) === 'true';
    } catch {
      return false;
    }
  });
  const [activeIngestTab, setActiveIngestTab] = useState<IngestTab>('files');
  const [authMode, setAuthMode] = useState<AuthMode>('signin');
  const [activeDrawer, setActiveDrawer] = useState<DrawerKind>(null);

  const [apiBase, setApiBase] = useState<string>(() => resolveInitialApiBase());
  const [token, setToken] = useState<string>(() => {
    try {
      return localStorage.getItem(STORAGE_KEYS.token) || '';
    } catch {
      return '';
    }
  });
  const [userEmail, setUserEmail] = useState<string>(() => {
    try {
      return localStorage.getItem(STORAGE_KEYS.userEmail) || '';
    } catch {
      return '';
    }
  });

  const [authEmail, setAuthEmail] = useState('');
  const [authPassword, setAuthPassword] = useState('');
  const [manualBearer, setManualBearer] = useState('');
  const [authBusy, setAuthBusy] = useState(false);

  const [sources, setSources] = useState<SourceRecord[]>(() => createSampleSources());
  const [threads, setThreads] = useState<ThreadRecord[]>(() => loadThreadsFromStorage());
  const [activeThreadId, setActiveThreadId] = useState<string>(() => {
    try {
      return localStorage.getItem(STORAGE_KEYS.activeThreadId) || 'thread-1';
    } catch {
      return 'thread-1';
    }
  });
  const [selectedSourceId, setSelectedSourceId] = useState<string | null>('src-q4-metrics');
  const [selectedChunkId, setSelectedChunkId] = useState<string | null>('chk-q4-1');
  const [uploadQueue, setUploadQueue] = useState<UploadQueueItem[]>([]);

  const [singleUrl, setSingleUrl] = useState('');
  const [batchUrls, setBatchUrls] = useState('');
  const [rawTitle, setRawTitle] = useState('');
  const [rawText, setRawText] = useState('');
  const [prompt, setPrompt] = useState('');
  const [sendingPrompt, setSendingPrompt] = useState(false);
  const [dropActive, setDropActive] = useState(false);

  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsState>({
    connected: false,
    healthStatus: 'Unchecked',
    preflightStatus: 'Unchecked',
    supabaseStatus: 'Unchecked',
    rttMs: null,
    logs: [],
  });

  const filePickerRef = useRef<HTMLInputElement | null>(null);
  const promptInputRef = useRef<HTMLTextAreaElement | null>(null);
  const threadFeedRef = useRef<HTMLDivElement | null>(null);

  const pushToast = useCallback((text: string, tone: ToastMessage['tone'] = 'info') => {
    const id = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, text, tone }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3200);
  }, []);

  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEYS.theme);
      if (saved === 'dark' || saved === 'light') {
        document.documentElement.classList.toggle('dark', saved === 'dark');
      } else if (window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
        document.documentElement.classList.add('dark');
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEYS.leftCollapsed, String(leftCollapsed));
    } catch {
      // Ignore
    }
  }, [leftCollapsed]);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEYS.threads, JSON.stringify(threads));
      localStorage.setItem(STORAGE_KEYS.activeThreadId, activeThreadId);
    } catch {
      // Ignore
    }
  }, [threads, activeThreadId]);

  const toggleTheme = () => {
    const nextDark = !document.documentElement.classList.contains('dark');
    document.documentElement.classList.toggle('dark', nextDark);
    try {
      localStorage.setItem(STORAGE_KEYS.theme, nextDark ? 'dark' : 'light');
    } catch {
      // Ignore
    }
  };

  const toggleLeftRail = useCallback(() => {
    if (window.innerWidth < 1024) {
      setMobileNavOpen((prev) => !prev);
    } else {
      setLeftCollapsed((prev) => !prev);
    }
  }, []);

  const appendDiagLog = useCallback((line: string) => {
    const ts = new Date().toLocaleTimeString();
    setDiagnostics((prev) => ({
      ...prev,
      logs: [`[${ts}] ${line}`, ...prev.logs].slice(0, 30),
    }));
  }, []);

  const runDiagnosticsProbe = useCallback(
    async (overrideBase?: string) => {
      const cleanBase = (overrideBase ?? apiBase).trim().replace(/\/+$/, '') || resolveDefaultApiBase();
      setApiBase(cleanBase);
      try {
        localStorage.setItem(STORAGE_KEYS.apiBase, cleanBase);
      } catch {
        // Ignore
      }

      setDiagnostics((prev) => ({ ...prev, healthStatus: 'Probing…' }));

      let preflightSummary = '—';
      try {
        const pRes = await fetchWithTimeout(
          `${cleanBase}/api/v1/auth/signin`,
          {
            method: 'OPTIONS',
            headers: {
              Origin: window.location.origin,
              'Access-Control-Request-Method': 'POST',
              'Access-Control-Request-Headers': 'authorization,content-type',
            },
          },
          6000
        );
        const allowOrigin = pRes.headers.get('access-control-allow-origin') || 'none';
        preflightSummary = `${pRes.status} (ACAO: ${allowOrigin})`;
        appendDiagLog(`OPTIONS /api/v1/auth/signin -> ${preflightSummary}`);
      } catch (err) {
        const e = err as Error;
        preflightSummary = e?.name === 'AbortError' ? 'Timeout (6s)' : `Error (${e?.message || 'network'})`;
        appendDiagLog(`OPTIONS preflight -> ${preflightSummary}`);
      }

      const sbT0 = performance.now();
      let sbSummary = '—';
      try {
        const sbRes = await fetchWithTimeout(SUPABASE_AUTH_HEALTH_URL, { method: 'GET' }, 6000);
        const sbMs = Math.round(performance.now() - sbT0);
        sbSummary = `${sbRes.status} (${sbMs} ms)`;
        appendDiagLog(`GET supabase /auth/v1/health -> ${sbSummary}`);
      } catch (sbErr) {
        const e = sbErr as Error;
        const sbMs = Math.round(performance.now() - sbT0);
        sbSummary = e?.name === 'AbortError' ? `Timeout (${sbMs} ms)` : `Err/CORS (${sbMs} ms)`;
        appendDiagLog(`GET supabase /auth/v1/health -> ${sbSummary}`);
      }

      const t0 = performance.now();
      try {
        const hRes = await fetchWithTimeout(`${cleanBase}/openapi.json`, { method: 'GET' }, 6000);
        const rtt = Math.round(performance.now() - t0);
        const statusText = `${hRes.status} ${hRes.statusText || ''}`.trim();
        setDiagnostics((prev) => ({
          ...prev,
          connected: hRes.ok,
          healthStatus: statusText,
          preflightStatus: preflightSummary,
          supabaseStatus: sbSummary,
          rttMs: rtt,
        }));
        appendDiagLog(`GET /openapi.json -> ${statusText} in ${rtt} ms`);
      } catch (err) {
        const e = err as Error;
        const rtt = Math.round(performance.now() - t0);
        const offlineText = e?.name === 'AbortError' ? 'Timeout · Local Mode' : 'Offline / Local Mode';
        setDiagnostics((prev) => ({
          ...prev,
          connected: false,
          healthStatus: offlineText,
          preflightStatus: preflightSummary,
          supabaseStatus: sbSummary,
          rttMs: rtt,
        }));
        appendDiagLog(`Backend probe (${rtt} ms): ${offlineText}`);
      }
    },
    [apiBase, appendDiagLog]
  );

  useEffect(() => {
    void runDiagnosticsProbe();
  }, [runDiagnosticsProbe]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = document.activeElement?.tagName;
      const typing = tag === 'INPUT' || tag === 'TEXTAREA';
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        toggleLeftRail();
      } else if (!typing && e.key === '[') {
        e.preventDefault();
        toggleLeftRail();
      } else if (e.key === 'Escape') {
        setActiveDrawer(null);
        setMobileNavOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [toggleLeftRail]);

  const activeThread = useMemo(
    () => threads.find((t) => t.id === activeThreadId) ?? threads[0] ?? null,
    [threads, activeThreadId]
  );

  const activeSource = useMemo(
    () => sources.find((s) => s.id === selectedSourceId) ?? sources[0] ?? null,
    [sources, selectedSourceId]
  );

  const activeChunk = useMemo(() => {
    if (!activeSource) return null;
    return (
      activeSource.chunks.find((c) => c.id === selectedChunkId) ??
      activeSource.chunks[0] ??
      null
    );
  }, [activeSource, selectedChunkId]);

  const totalChunks = useMemo(
    () => sources.reduce((acc, s) => acc + s.chunks.length, 0),
    [sources]
  );

  const activeJobsCount = useMemo(
    () => uploadQueue.filter((item) => item.progress < 100 && !item.error).length,
    [uploadQueue]
  );

  const selectProvenance = useCallback(
    (sourceId: string, chunkId?: string | null) => {
      const src = sources.find((s) => s.id === sourceId) ?? sources[0];
      if (!src) return;
      const chk = src.chunks.find((c) => c.id === chunkId) ?? src.chunks[0] ?? null;
      setSelectedSourceId(src.id);
      setSelectedChunkId(chk ? chk.id : null);
      setRightCollapsed(false);
    },
    [sources]
  );

  const upsertSourceRecord = useCallback((record: SourceRecord, replaceExistingId?: string | null) => {
    setSources((prev) => {
      if (replaceExistingId) {
        const idx = prev.findIndex((s) => s.id === replaceExistingId);
        if (idx !== -1) {
          const next = [...prev];
          next[idx] = { ...record, id: replaceExistingId };
          return next;
        }
      }
      return [record, ...prev];
    });
    setSelectedSourceId(replaceExistingId || record.id);
    setSelectedChunkId(record.chunks[0]?.id ?? null);
  }, []);

  const updateQueueItem = useCallback((queueId: string, patch: Partial<UploadQueueItem>) => {
    setUploadQueue((prev) =>
      prev.map((item) => (item.id === queueId ? { ...item, ...patch } : item))
    );
  }, []);

  const ingestFiles = useCallback(
    async (fileList: FileList | null) => {
      const files = Array.from(fileList || []);
      if (!files.length) return;

      for (const file of files) {
        const queueId = `up-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
        const fmt = detectFormat(file.name);
        setUploadQueue((prev) => [
          {
            id: queueId,
            name: file.name,
            format: fmt,
            sizeBytes: file.size,
            progress: 18,
            status: 'Parsing locally…',
            error: false,
          },
          ...prev,
        ]);

        try {
          const chunks = await parseFileToChunks(file);
          updateQueueItem(queueId, { progress: 60, status: 'Indexing…', error: false });

          let remoteIndexed = false;
          const baseUrl = apiBase.replace(/\/+$/, '');
          const headers: Record<string, string> = {};
          if (token) headers.Authorization = `Bearer ${token}`;

          try {
            const formData = new FormData();
            formData.append('file', file);
            const uploadRes = await fetchWithTimeout(
              `${baseUrl}/api/v1/rag/docs/upload`,
              { method: 'POST', headers, body: formData },
              8000
            );
            if (uploadRes.ok) {
              remoteIndexed = true;
            } else if (uploadRes.status === 404 || uploadRes.status === 405) {
              const ingestRes = await fetchWithTimeout(
                `${baseUrl}/api/v1/rag/docs/ingest`,
                {
                  method: 'POST',
                  headers: { ...headers, 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    filename: file.name,
                    format: fmt,
                    chunks: chunks.map((c, i) => ({ index: i, locator: c.locator, text: c.text })),
                  }),
                },
                8000
              );
              if (ingestRes.ok) remoteIndexed = true;
            }
          } catch {
            remoteIndexed = false;
          }

          const rawCombined = chunks.map((c) => c.text).join(' ');
          upsertSourceRecord({
            id: `src-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
            name: file.name,
            kind: 'file',
            format: fmt,
            sizeBytes: file.size,
            rawText: rawCombined,
            uploadedAt: remoteIndexed ? 'Indexed · API' : 'Indexed · Local',
            chunks,
          });

          updateQueueItem(queueId, {
            progress: 100,
            status: remoteIndexed
              ? `Indexed (${chunks.length} chunks · API)`
              : `Indexed (${chunks.length} chunks)`,
            error: false,
          });
          pushToast(`${file.name} indexed (${chunks.length} chunks)`, 'success');
        } catch (err) {
          const e = err as Error;
          updateQueueItem(queueId, {
            progress: 100,
            status: `Failed: ${e?.message || 'parse error'}`,
            error: true,
          });
          pushToast(`Could not process ${file.name}`, 'error');
        }
      }
    },
    [apiBase, token, pushToast, updateQueueItem, upsertSourceRecord]
  );

  const ingestUrlList = useCallback(
    async (urls: string[], replaceSourceId?: string | null) => {
      const cleanUrls = (urls || []).map((u) => String(u || '').trim()).filter(Boolean);
      if (!cleanUrls.length) return;

      for (const targetUrl of cleanUrls) {
        const queueId = `url-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
        setUploadQueue((prev) => [
          {
            id: queueId,
            name: targetUrl,
            format: 'URL',
            sizeBytes: targetUrl.length,
            progress: 20,
            status: 'Fetching & ingesting URL…',
            error: false,
          },
          ...prev,
        ]);

        try {
          let extractedText = '';
          let apiChunks: ChunkItem[] | null = null;
          let remoteIndexed = false;
          const baseUrl = apiBase.replace(/\/+$/, '');
          const headers: Record<string, string> = { 'Content-Type': 'application/json' };
          if (token) headers.Authorization = `Bearer ${token}`;

          try {
            const res = await fetchWithTimeout(
              `${baseUrl}/api/v1/rag/docs/ingest`,
              {
                method: 'POST',
                headers,
                body: JSON.stringify({ url: targetUrl, source_url: targetUrl }),
              },
              8000
            );
            if (res.ok) {
              const data = (await res.json().catch(() => ({}))) as {
                chunks?: Array<{ id?: string; locator?: string; score?: number; text?: string; content?: string }>;
                text?: string;
                content?: string;
              };
              remoteIndexed = true;
              if (Array.isArray(data.chunks) && data.chunks.length) {
                apiChunks = data.chunks.map((c, i) => ({
                  id: c.id || `chk-url-${Date.now()}-${i}`,
                  locator: c.locator || `URL Chunk ${i + 1}`,
                  score: typeof c.score === 'number' ? c.score : 0.9,
                  text: c.text || c.content || '',
                }));
              }
              if (typeof data.text === 'string' || typeof data.content === 'string') {
                extractedText = data.text || data.content || '';
              }
            }
          } catch {
            // Fallback to client fetch below
          }

          updateQueueItem(queueId, { progress: 60, status: 'Extracting content…', error: false });

          if (!apiChunks && !extractedText) {
            try {
              const directRes = await fetchWithTimeout(targetUrl, {}, 6000);
              if (directRes.ok) {
                const bodyStr = await directRes.text();
                extractedText = htmlToReadableText(bodyStr);
              }
            } catch {
              extractedText = `Ingested URL reference ${targetUrl}. Direct browser fetch was restricted by cross-origin policy; queued for backend crawler/retriever.`;
            }
          }

          const chunks =
            apiChunks && apiChunks.length
              ? apiChunks
              : chunkTextSegments(extractedText, targetUrl, 'URL', 'Section');

          const parsedTitle = (() => {
            try {
              const u = new URL(targetUrl);
              return `${u.hostname}${u.pathname === '/' ? '' : u.pathname}`;
            } catch {
              return targetUrl;
            }
          })();

          upsertSourceRecord(
            {
              id: `src-url-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
              name: parsedTitle,
              url: targetUrl,
              kind: 'url',
              format: 'URL',
              sizeBytes: extractedText.length || targetUrl.length,
              rawText: extractedText,
              uploadedAt: remoteIndexed ? 'Ingested · API' : 'Ingested · Local',
              chunks,
            },
            replaceSourceId
          );

          updateQueueItem(queueId, {
            progress: 100,
            status: remoteIndexed
              ? `Ingested (${chunks.length} chunks · API)`
              : `Ingested (${chunks.length} chunks)`,
            error: false,
          });
          pushToast(`Ingested ${parsedTitle} (${chunks.length} chunks)`, 'success');
        } catch (err) {
          const e = err as Error;
          updateQueueItem(queueId, {
            progress: 100,
            status: `Failed: ${e?.message || 'ingest error'}`,
            error: true,
          });
          pushToast(`URL ingestion failed: ${targetUrl}`, 'error');
        }
      }
    },
    [apiBase, token, pushToast, updateQueueItem, upsertSourceRecord]
  );

  const ingestRawText = useCallback(
    async (title: string, content: string, replaceSourceId?: string | null) => {
      const trimmed = String(content || '').trim();
      if (!trimmed) {
        pushToast('Enter text or markdown before ingesting', 'warn');
        return;
      }
      const cleanTitle =
        (title || '').trim() || `Raw_Snippet_${new Date().toLocaleTimeString()}.md`;
      const queueId = `raw-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;

      setUploadQueue((prev) => [
        {
          id: queueId,
          name: cleanTitle,
          format: 'TEXT/MD',
          sizeBytes: trimmed.length,
          progress: 35,
          status: 'Chunking text…',
          error: false,
        },
        ...prev,
      ]);

      const chunks = chunkTextSegments(trimmed, cleanTitle, 'MD', 'Block');
      let remoteIndexed = false;
      const baseUrl = apiBase.replace(/\/+$/, '');
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;

      try {
        const res = await fetchWithTimeout(
          `${baseUrl}/api/v1/rag/docs/ingest`,
          {
            method: 'POST',
            headers,
            body: JSON.stringify({
              title: cleanTitle,
              format: 'markdown',
              text: trimmed,
              chunks: chunks.map((c, i) => ({ index: i, locator: c.locator, text: c.text })),
            }),
          },
          8000
        );
        if (res.ok) remoteIndexed = true;
      } catch {
        remoteIndexed = false;
      }

      upsertSourceRecord(
        {
          id: `src-raw-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
          name: cleanTitle,
          kind: 'raw',
          format: 'MD',
          sizeBytes: trimmed.length,
          rawText: trimmed,
          uploadedAt: remoteIndexed ? 'Ingested · API' : 'Ingested · Local',
          chunks,
        },
        replaceSourceId
      );

      updateQueueItem(queueId, {
        progress: 100,
        status: remoteIndexed
          ? `Ingested (${chunks.length} chunks · API)`
          : `Ingested (${chunks.length} chunks)`,
        error: false,
      });
      pushToast(`Ingested "${cleanTitle}" (${chunks.length} chunks)`, 'success');
    },
    [apiBase, token, pushToast, updateQueueItem, upsertSourceRecord]
  );

  const refreshSource = async (sourceId: string) => {
    const src = sources.find((s) => s.id === sourceId);
    if (!src) return;
    if (src.kind === 'url' && src.url) {
      await ingestUrlList([src.url], src.id);
    } else if (src.kind === 'raw' && src.rawText) {
      await ingestRawText(src.name, src.rawText, src.id);
    } else {
      const refreshedChunks = chunkTextSegments(
        src.rawText || src.chunks.map((c) => c.text).join(' '),
        src.name,
        src.format,
        'Segment'
      );
      upsertSourceRecord({ ...src, chunks: refreshedChunks, uploadedAt: 'Re-indexed · Local' }, src.id);
      pushToast(`Re-indexed ${src.name} (${refreshedChunks.length} chunks)`, 'success');
    }
  };

  const deleteSource = (sourceId: string) => {
    const removed = sources.find((s) => s.id === sourceId);
    const remaining = sources.filter((s) => s.id !== sourceId);
    setSources(remaining);
    if (selectedSourceId === sourceId) {
      const next = remaining[0] || null;
      setSelectedSourceId(next ? next.id : null);
      setSelectedChunkId(next?.chunks[0]?.id ?? null);
    }
    if (removed) {
      pushToast(`Removed source "${removed.name}"`, 'info');
    }
  };

  const buildLocalGroundedResponse = useCallback(
    (query: string): Omit<ChatMessage, 'id' | 'role'> => {
      const qLower = query.toLowerCase();
      const keywords = qLower
        .replace(/[^a-z0-9\s]/g, ' ')
        .split(/\s+/)
        .filter((w) => w.length > 3);

      const scored: Array<{ hits: number; score: number; source: SourceRecord; chunk: ChunkItem }> = [];
      for (const src of sources) {
        for (const chk of src.chunks) {
          const textLower = chk.text.toLowerCase();
          let hits = 0;
          for (const kw of keywords) {
            if (textLower.includes(kw)) hits += 1;
          }
          if (hits > 0) {
            scored.push({
              hits,
              score: Math.min(0.98, Number((0.68 + hits * 0.08).toFixed(2))),
              source: src,
              chunk: chk,
            });
          }
        }
      }

      scored.sort((a, b) => b.hits - a.hits || b.score - a.score);
      const top = scored.slice(0, 3);

      const asksOutOfCorpus =
        qLower.includes('outside our indexed') ||
        qLower.includes('subprocessor') ||
        qLower.includes('unindexed') ||
        qLower.includes('not in the') ||
        top.length === 0;

      if (asksOutOfCorpus && top.length === 0) {
        return {
          abstained: true,
          confidence: 'Abstained · No Grounding Match',
          answer: `I abstained from answering "${query}" because no retrieved chunks in your currently ingested files, URLs, or notes provide verified evidence for this claim.`,
          citations: [],
        };
      }

      const chosen = top.length
        ? top
        : sources[0] && sources[0].chunks[0]
          ? [{ hits: 1, score: 0.85, source: sources[0], chunk: sources[0].chunks[0] }]
          : [];

      const citations: CitationItem[] = chosen.map((item, idx) => ({
        ref: `S${idx + 1}`,
        sourceId: item.source.id,
        chunkId: item.chunk.id,
        docName: item.source.name,
        format: item.source.format,
        locator: item.chunk.locator,
        score: item.score,
        excerpt: item.chunk.text,
      }));

      const synthesized = citations.map((c) => `${c.excerpt} [${c.ref}]`).join(' ');

      return {
        abstained: false,
        confidence: 'Grounded · Verified Chunks',
        answer: synthesized || 'No indexed chunks available yet.',
        citations,
      };
    },
    [sources]
  );

  const handleAskPrompt = useCallback(
    async (promptText: string) => {
      const trimmed = (promptText || '').trim();
      if (!trimmed || !activeThread || sendingPrompt) return;

      setSendingPrompt(true);
      const targetThreadId = activeThread.id;

      setThreads((prev) =>
        prev.map((t) => {
          if (t.id !== targetThreadId) return t;
          const nextTitle =
            t.messages.length === 0
              ? trimmed.slice(0, 42) + (trimmed.length > 42 ? '…' : '')
              : t.title;
          return {
            ...t,
            title: nextTitle,
            updatedLabel: 'Just now',
            messages: [
              ...t.messages,
              { id: `msg-u-${Date.now()}`, role: 'user', text: trimmed },
            ],
          };
        })
      );

      let assistantPayload: Omit<ChatMessage, 'id' | 'role'> | null = null;
      const baseUrl = apiBase.replace(/\/+$/, '');
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;

      try {
        const res = await fetchWithTimeout(
          `${baseUrl}/api/v1/rag/query`,
          {
            method: 'POST',
            headers,
            body: JSON.stringify({ query: trimmed }),
          },
          10000
        );
        if (res.ok) {
          const data = (await res.json()) as {
            abstained?: boolean;
            answer?: string;
            citations?: Array<{
              ref?: string;
              source_id?: string;
              doc_name?: string;
              format?: string;
              locator?: string;
              score?: number;
              excerpt?: string;
            }>;
          };
          const rawCitations = Array.isArray(data.citations) ? data.citations : [];
          const mappedCitations: CitationItem[] = rawCitations.map((c, idx) => {
            const matchedSource =
              sources.find((s) => s.name === c.doc_name || s.id === c.source_id) || sources[0];
            const matchedChunk = matchedSource?.chunks[idx] || matchedSource?.chunks[0];
            return {
              ref: c.ref || `S${idx + 1}`,
              sourceId: matchedSource?.id || 'api-src',
              chunkId: matchedChunk?.id || `api-chk-${idx}`,
              docName: c.doc_name || matchedSource?.name || 'Indexed Source',
              format: c.format || matchedSource?.format || 'DOC',
              locator: c.locator || matchedChunk?.locator || 'Retrieved Chunk',
              score: typeof c.score === 'number' ? c.score : 0.9,
              excerpt: c.excerpt || matchedChunk?.text || '',
            };
          });
          assistantPayload = {
            abstained: Boolean(data.abstained),
            confidence: data.abstained ? 'Abstained · API' : 'Grounded · API',
            answer: data.answer || 'No answer returned.',
            citations: mappedCitations,
          };
        }
      } catch {
        // Fallback to local chunk retrieval below
      }

      if (!assistantPayload) {
        assistantPayload = buildLocalGroundedResponse(trimmed);
      }

      setThreads((prev) =>
        prev.map((t) =>
          t.id === targetThreadId
            ? {
                ...t,
                messages: [
                  ...t.messages,
                  { id: `msg-a-${Date.now()}`, role: 'assistant', ...assistantPayload },
                ],
              }
            : t
        )
      );

      if (assistantPayload.citations && assistantPayload.citations.length > 0) {
        const first = assistantPayload.citations[0];
        selectProvenance(first.sourceId, first.chunkId);
      }

      setSendingPrompt(false);
      window.requestAnimationFrame(() => {
        if (threadFeedRef.current) {
          threadFeedRef.current.scrollTop = threadFeedRef.current.scrollHeight;
        }
      });
    },
    [activeThread, apiBase, buildLocalGroundedResponse, selectProvenance, sendingPrompt, sources, token]
  );

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const email = authEmail.trim();
    const password = authPassword;
    if (!email || !password) {
      pushToast('Enter both email and password', 'warn');
      return;
    }

    setAuthBusy(true);
    const isSignup = authMode === 'signup';
    const endpoint = isSignup ? '/api/v1/auth/signup' : '/api/v1/auth/signin';
    const baseUrl = apiBase.replace(/\/+$/, '');

    try {
      const res = await fetchWithTimeout(
        `${baseUrl}${endpoint}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password }),
        },
        10000
      );
      const data = (await res.json().catch(() => ({}))) as {
        detail?: string;
        message?: string;
        access_token?: string;
        session?: { access_token?: string };
        user?: { email?: string };
      };
      if (!res.ok) {
        throw new Error(
          data.detail || data.message || `${isSignup ? 'Sign-up' : 'Sign-in'} failed (${res.status})`
        );
      }
      const accessToken = data.access_token || data.session?.access_token || '';
      const resolvedEmail = data.user?.email || email;
      setUserEmail(resolvedEmail);
      localStorage.setItem(STORAGE_KEYS.userEmail, resolvedEmail);

      if (accessToken) {
        queryClient.clear();
        setToken(accessToken);
        localStorage.setItem(STORAGE_KEYS.token, accessToken);
        pushToast(
          isSignup ? `Account created & signed in as ${resolvedEmail}` : `Signed in as ${resolvedEmail}`,
          'success'
        );
      } else {
        pushToast('Account created — check your email to confirm before signing in', 'info');
        setAuthMode('signin');
      }
    } catch (err) {
      const eObj = err as Error;
      const msg =
        eObj?.name === 'AbortError'
          ? `${isSignup ? 'Sign-up' : 'Sign-in'} timed out after 10s`
          : eObj?.message || 'Authentication request error';
      pushToast(msg, 'error');
    } finally {
      setAuthBusy(false);
    }
  };

  const handleSignOut = async () => {
    const baseUrl = apiBase.replace(/\/+$/, '');
    if (token) {
      try {
        await fetchWithTimeout(
          `${baseUrl}/api/v1/auth/signout`,
          {
            method: 'POST',
            headers: { Authorization: `Bearer ${token}` },
          },
          5000
        );
      } catch {
        // Proceed with clearing local session
      }
    }
    setToken('');
    setUserEmail('');
    localStorage.removeItem(STORAGE_KEYS.token);
    localStorage.removeItem(STORAGE_KEYS.userEmail);
    await supabase.auth.signOut().catch(() => {});
    queryClient.clear();
    pushToast('Signed out', 'info');
  };

  const handleApplyBearer = () => {
    const cleaned = manualBearer.trim().replace(/^Bearer\s+/i, '');
    queryClient.clear();
    setToken(cleaned);
    if (cleaned) {
      localStorage.setItem(STORAGE_KEYS.token, cleaned);
    } else {
      localStorage.removeItem(STORAGE_KEYS.token);
    }
    pushToast(cleaned ? 'Bearer token applied' : 'Bearer token cleared', 'success');
  };

  const handleVerifySession = async () => {
    if (!token) {
      pushToast('No bearer token set', 'warn');
      return;
    }
    try {
      const baseUrl = apiBase.replace(/\/+$/, '');
      const res = await fetchWithTimeout(
        `${baseUrl}/api/v1/auth/session`,
        { headers: { Authorization: `Bearer ${token}` } },
        6000
      );
      if (res.ok) {
        const data = (await res.json()) as { user?: { email?: string } };
        if (data.user?.email) {
          setUserEmail(data.user.email);
          localStorage.setItem(STORAGE_KEYS.userEmail, data.user.email);
        }
        pushToast('Session token verified', 'success');
      } else {
        pushToast(`Session check returned ${res.status}`, 'warn');
      }
    } catch (err) {
      const eObj = err as Error;
      const msg = eObj?.name === 'AbortError' ? 'Session verify timed out' : eObj?.message || 'network';
      pushToast(`Session verify failed: ${msg}`, 'error');
    }
  };

  const handleCopyOrigin = () => {
    const origin = window.location.origin || '';
    const ta = document.createElement('textarea');
    ta.value = origin;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand('copy');
      pushToast(`Copied origin: ${origin}`, 'success');
    } catch {
      pushToast(`Origin: ${origin}`, 'info');
    } finally {
      ta.remove();
    }
  };

  const handleNewThread = () => {
    const id = `thread-${Date.now()}`;
    setThreads((prev) => [
      { id, title: 'New RAG Thread', updatedLabel: 'Now', messages: [] },
      ...prev,
    ]);
    setActiveThreadId(id);
    setMobileNavOpen(false);
    promptInputRef.current?.focus();
  };

  const statusDotClass = diagnostics.connected
    ? 'bg-emerald-500 gemini-pulse'
    : diagnostics.healthStatus === 'Probing…'
      ? 'bg-amber-500'
      : 'bg-slate-400';

  const statusText = diagnostics.connected
    ? 'API Connected'
    : diagnostics.healthStatus === 'Probing…'
      ? 'Checking API…'
      : 'Local Mode';

  return (
    <div className="bg-[#F8FAFD] dark:bg-[#0F1115] text-[#0F172A] dark:text-[#E2E8F0] font-sans antialiased selection:bg-[#1A73E8]/15 selection:text-[#1A73E8]">
      <style>{`
        .chunk-active-highlight {
          outline: 2px solid #1A73E8;
          background-color: rgba(26, 115, 232, 0.08);
        }
        @keyframes bintuPulse {
          0% { box-shadow: 0 0 0 0 rgba(26, 115, 232, 0.42); }
          70% { box-shadow: 0 0 0 7px rgba(26, 115, 232, 0); }
          100% { box-shadow: 0 0 0 0 rgba(26, 115, 232, 0); }
        }
        .gemini-pulse {
          box-shadow: 0 0 0 0 rgba(26, 115, 232, 0.45);
          animation: bintuPulse 2.4s infinite;
        }
        @keyframes cardFadeUp {
          from { opacity: 0; transform: translateY(6px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .card-enter {
          animation: cardFadeUp 0.22s ease-out;
        }
        @media print {
          @page { size: auto; margin: 14mm; }
          html, body {
            background: #FFFFFF !important;
            color: #0F172A !important;
            height: auto !important;
            overflow: visible !important;
            font-size: 11pt;
          }
          .no-print { display: none !important; }
          #appShell, #workspaceGrid, #centerPane, #rightInspector, #threadFeed {
            display: block !important;
            width: 100% !important;
            max-width: 100% !important;
            height: auto !important;
            overflow: visible !important;
            border: none !important;
            box-shadow: none !important;
            background: #FFFFFF !important;
            padding: 0 !important;
            margin: 0 !important;
          }
          .print-section-break {
            page-break-before: always;
            break-before: page;
            margin-top: 16pt;
          }
          .print-avoid-break, article {
            break-inside: avoid;
            page-break-inside: avoid;
            box-shadow: none !important;
            border: 1px solid #CBD5E1 !important;
            background: #FFFFFF !important;
            color: #0F172A !important;
          }
        }
      `}</style>

      {/* Toast Notification Stack */}
      <div
        id="toastStack"
        className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-3 sm:px-0"
      >
        {toasts.map((t) => {
          const palette: Record<ToastMessage['tone'], string> = {
            info: 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900 border-slate-700/40',
            success: 'bg-emerald-700 text-white border-emerald-500/40',
            warn: 'bg-amber-600 text-white border-amber-400/40',
            error: 'bg-rose-700 text-white border-rose-500/40',
          };
          return (
            <div
              key={t.id}
              className={`card-enter pointer-events-auto px-4 py-2.5 rounded-2xl border text-xs font-medium shadow-float ${palette[t.tone]}`}
            >
              {t.text}
            </div>
          );
        })}
      </div>

      {/* App Shell */}
      <div id="appShell" className="min-h-screen lg:h-screen flex flex-col lg:overflow-hidden">
        {/* Top Header Bar */}
        <header
          id="topHeader"
          className="sticky top-0 z-30 shrink-0 bg-white/90 dark:bg-[#161920]/90 backdrop-blur-md border-b border-[#E2E8F0] dark:border-[#272C36] px-3 sm:px-5 py-2.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex items-center gap-2 sm:gap-3 min-w-0">
              <button
                id="leftRailToggleBtn"
                type="button"
                onClick={toggleLeftRail}
                title="Toggle left navigation rail ([ or Ctrl/Cmd+B)"
                aria-label="Toggle left navigation rail"
                className="no-print p-2.5 rounded-xl bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] text-[#334155] dark:text-[#CBD5E1] transition-colors shrink-0"
              >
                <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="3" y="3" width="18" height="18" rx="2" />
                  <path d="M9 3v18" />
                </svg>
              </button>

              <a href="#top" className="flex items-center gap-2.5 min-w-0 group">
                <div className="w-9 h-9 rounded-2xl bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] flex items-center justify-center shrink-0 group-hover:scale-[1.03] transition-transform">
                  <BrandMark className="w-5 h-5" />
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm sm:text-base tracking-tight truncate">
                      Bintu
                    </span>
                  </div>
                </div>
              </a>
            </div>

            <div className="flex-1 flex flex-wrap items-center justify-center gap-2">
              <div className="no-print flex items-center bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] rounded-xl px-2.5 py-1.5 gap-1.5">
                <label
                  htmlFor="apiBaseInput"
                  className="text-xs font-medium text-[#64748B] dark:text-[#94A3B8] hidden xl:inline"
                >
                  API
                </label>
                <input
                  id="apiBaseInput"
                  type="text"
                  value={apiBase}
                  onChange={(e) => setApiBase(e.target.value)}
                  onBlur={() => {
                    const clean = apiBase.trim().replace(/\/+$/, '') || resolveDefaultApiBase();
                    setApiBase(clean);
                    try {
                      localStorage.setItem(STORAGE_KEYS.apiBase, clean);
                    } catch {
                      // Ignore
                    }
                  }}
                  aria-label="Backend API Base URL"
                  className="bg-transparent text-xs font-mono text-[#0F172A] dark:text-[#E2E8F0] w-36 sm:w-44 focus:outline-none"
                />
                <button
                  id="pingApiBtn"
                  type="button"
                  onClick={() => void runDiagnosticsProbe(apiBase)}
                  title="Test connection to backend API"
                  className="text-xs font-medium px-2 py-0.5 rounded-lg bg-white dark:bg-[#161920] hover:bg-[#E2E8F0] dark:hover:bg-[#2A3140] border border-[#E2E8F0] dark:border-[#2C3240] transition-colors"
                >
                  Check
                </button>
              </div>

              <button
                id="statusPillBtn"
                type="button"
                onClick={() => setActiveDrawer('diag')}
                title="Open CORS & Latency Diagnostics"
                className="no-print inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] hover:border-[#1A73E8]/50 transition-colors"
              >
                <span id="statusDot" className={`w-2 h-2 rounded-full ${statusDotClass}`} />
                <span id="statusLabel">{statusText}</span>
                <span id="statusLatency" className="font-mono text-xs text-[#64748B] dark:text-[#94A3B8]">
                  {diagnostics.rttMs !== null ? `${diagnostics.rttMs}ms` : '—'}
                </span>
              </button>

              <button
                id="openAuthBtn"
                type="button"
                onClick={() => setActiveDrawer('auth')}
                className="no-print inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] border border-[#E2E8F0] dark:border-[#2C3240] transition-colors"
              >
                <svg className="w-3.5 h-3.5 text-[#1A73E8]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="3" y="11" width="18" height="11" rx="2" />
                  <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                </svg>
                <span id="authHeaderLabel">{token ? userEmail || 'Signed In' : 'Sign In'}</span>
              </button>

              <button
                id="openDiagBtn"
                type="button"
                onClick={() => setActiveDrawer('diag')}
                className="no-print inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] border border-[#E2E8F0] dark:border-[#2C3240] transition-colors"
              >
                <svg className="w-3.5 h-3.5 text-[#9B72CB]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
                </svg>
                <span className="hidden sm:inline">Diagnostics</span>
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                id="printWorkspaceBtn"
                type="button"
                onClick={() => window.print()}
                title="Print or Save Thread & Provenance as PDF"
                className="no-print inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-[#1A73E8] hover:bg-[#155EC0] text-white shadow-sm transition-colors"
              >
                <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <polyline points="6 9 6 2 18 2 18 9" />
                  <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
                  <rect x="6" y="14" width="12" height="8" />
                </svg>
                <span>Print / PDF</span>
              </button>

              <button
                id="themeToggleBtn"
                type="button"
                onClick={toggleTheme}
                aria-label="Toggle light or dark mode"
                title="Toggle light or dark mode"
                className="no-print p-2 rounded-xl bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] border border-[#E2E8F0] dark:border-[#2C3240] transition-colors"
              >
                <svg className="w-4 h-4 hidden dark:block text-amber-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                </svg>
                <svg className="w-4 h-4 block dark:hidden text-[#334155]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              </button>
            </div>
          </div>
        </header>

        {/* Mobile Left Rail Backdrop */}
        {mobileNavOpen && (
          <div
            id="mobileNavBackdrop"
            onClick={() => setMobileNavOpen(false)}
            className="no-print fixed inset-0 z-30 bg-slate-950/45 backdrop-blur-[1px] lg:hidden"
          />
        )}

        {/* Three-Pane Workspace */}
        <div id="workspaceGrid" className="flex-1 min-h-0 flex flex-col lg:flex-row lg:overflow-hidden">
          {/* 1. Collapsible Left Navigation Rail */}
          <aside
            id="leftRail"
            aria-label="Workspace Navigation"
            className={`no-print fixed lg:static inset-y-0 left-0 z-40 shrink-0 bg-[#F0F4F9] dark:bg-[#161920] border-r border-[#E2E8F0] dark:border-[#272C36] flex flex-col transition-all duration-200 ${
              leftCollapsed ? 'lg:w-[4.5rem]' : 'lg:w-80 xl:w-96'
            } w-72 ${mobileNavOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
          >
            <div className="p-3 border-b border-[#E2E8F0] dark:border-[#272C36] flex items-center justify-between gap-2">
              <button
                id="newThreadBtn"
                type="button"
                onClick={handleNewThread}
                className="flex-1 inline-flex items-center justify-center gap-2 px-3 py-2 rounded-2xl bg-white dark:bg-[#1E232D] hover:bg-[#F8FAFC] dark:hover:bg-[#262C39] border border-[#E2E8F0] dark:border-[#2C3240] text-xs font-semibold shadow-sm transition-colors"
              >
                <svg className="w-4 h-4 text-[#1A73E8] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                  <path d="M12 5v14M5 12h14" />
                </svg>
                <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>New Thread</span>
              </button>

              <button
                id="collapseRailBtn"
                type="button"
                onClick={() => setLeftCollapsed((prev) => !prev)}
                title="Collapse rail ([)"
                aria-label="Collapse left navigation rail"
                className="p-2 rounded-xl hover:bg-white/70 dark:hover:bg-[#1E232D] text-[#475569] dark:text-[#94A3B8] transition-colors shrink-0"
              >
                <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M15 18l-6-6 6-6" />
                </svg>
              </button>
            </div>

            {/* Full Multi-Format File + URL + Batch URL + Raw Text Ingestion Hub */}
              <section
              id="ingestionHubPanel"
              aria-label="Multi-Format File, URL, and Raw Text Ingestion"
              className={`no-print border-b border-[#E2E8F0] dark:border-[#272C36] bg-white/80 dark:bg-[#12151C] px-3 py-3 max-h-[52vh] overflow-y-auto shrink-0 ${
                leftCollapsed ? 'lg:hidden' : ''
              }`}
            >
              <div className="max-w-4xl mx-auto space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="inline-flex rounded-2xl bg-[#F0F4F9] dark:bg-[#1E232D] p-1 border border-[#E2E8F0] dark:border-[#2C3240]">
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
                          onClick={() => setActiveIngestTab(tabKey)}
                          className={`ingest-tab-btn px-3 py-1 rounded-xl text-xs transition-colors ${
                            active
                              ? 'font-semibold bg-white dark:bg-[#161920] text-[#1A73E8] shadow-sm'
                              : 'font-medium text-[#475569] dark:text-[#94A3B8] hover:text-[#0F172A] dark:hover:text-white'
                          }`}
                        >
                          {tabLabel}
                        </button>
                      );
                    })}
                  </div>

                  <div className="flex items-center gap-2 text-xs text-[#64748B] dark:text-[#94A3B8]">
                    <span
                      id="activeJobsBadge"
                      className="font-mono px-2 py-0.5 rounded-full bg-[#F0F4F9] dark:bg-[#1E232D]"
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
                      className="px-2.5 py-1 rounded-xl font-medium bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] text-[#475569] dark:text-[#CBD5E1] transition-colors"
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
                        ? 'border-[#1A73E8] bg-[#1A73E8]/5'
                        : 'border-[#CBD5E1] dark:border-[#333B4D] hover:border-[#1A73E8] dark:hover:border-[#1A73E8] bg-[#F8FAFD] dark:bg-[#12151C]'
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
                    <div className="flex items-center justify-center py-1">
                      <div className="w-8 h-8 rounded-xl bg-[#1A73E8]/10 text-[#1A73E8] flex items-center justify-center">
                        <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                          <polyline points="17 8 12 3 7 8" />
                          <line x1="12" y1="3" x2="12" y2="15" />
                        </svg>
                      </div>
                    </div>
                </div>
                </div>

                {/* Tab 2: Single & Batch URL Ingestion */}
                <div
                  id="ingestTabUrls"
                  className={`${
                    activeIngestTab === 'urls' ? '' : 'hidden '
                  }rounded-2xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] p-3 space-y-2.5`}
                >
                  <div className="flex flex-col sm:flex-row gap-2">
                    <input
                      id="singleUrlInput"
                      type="url"
                      value={singleUrl}
                      onChange={(e) => setSingleUrl(e.target.value)}
                      placeholder="https://example.com/documentation-or-article"
                      aria-label="Single URL to ingest"
                      className="flex-1 px-3 py-2 rounded-xl text-xs font-mono bg-white dark:bg-[#161920] border border-[#CBD5E1] dark:border-[#2E3646] focus:outline-none focus:border-[#1A73E8]"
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
                      className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#1A73E8] hover:bg-[#155EC0] text-white transition-colors shrink-0"
                    >
                      Ingest URL
                    </button>
                  </div>
                  <div>
                    <label
                      htmlFor="batchUrlsTextarea"
                      className="block text-xs font-medium text-[#64748B] dark:text-[#94A3B8] mb-1"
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
                        className="flex-1 px-3 py-2 rounded-xl text-xs font-mono bg-white dark:bg-[#161920] border border-[#CBD5E1] dark:border-[#2E3646] focus:outline-none focus:border-[#1A73E8]"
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
                        className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#0D9488] hover:bg-[#0F766E] text-white transition-colors shrink-0 self-end sm:self-stretch"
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
                  }rounded-2xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] p-3 space-y-2.5`}
                >
                  <div className="flex flex-col sm:flex-row gap-2">
                    <input
                      id="rawTitleInput"
                      type="text"
                      value={rawTitle}
                      onChange={(e) => setRawTitle(e.target.value)}
                      placeholder="Source title (e.g., Architecture_Notes.md)"
                      aria-label="Raw text source title"
                      className="sm:w-64 px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-[#161920] border border-[#CBD5E1] dark:border-[#2E3646] focus:outline-none focus:border-[#1A73E8]"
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
                      className="sm:ml-auto px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-[#1A73E8] hover:bg-[#155EC0] text-white transition-colors shrink-0"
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
                    className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-[#161920] border border-[#CBD5E1] dark:border-[#2E3646] focus:outline-none focus:border-[#1A73E8]"
                  />

                {/* Ingestion Job Progress & Status Queue */}
                </div>
                <div id="uploadQueueList" className="space-y-2 max-h-44 overflow-y-auto pr-0.5">
                  {uploadQueue.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] px-3 py-2 text-xs space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="font-mono text-xs font-semibold px-1.5 py-0.5 rounded bg-[#1A73E8]/12 text-[#1A73E8] shrink-0">
                            {item.format}
                          </span>
                          <span className="font-medium truncate">{item.name}</span>
                          <span className="text-xs text-[#64748B] shrink-0">
                            {formatBytes(item.sizeBytes)}
                          </span>
                        </div>
                        <span
                          className={`font-mono text-xs shrink-0 ${
                            item.error ? 'text-rose-600' : 'text-[#0D9488] dark:text-teal-400'
                          }`}
                        >
                          {item.status}
                        </span>
                      </div>
                      <div className="w-full h-1.5 rounded-full bg-[#E2E8F0] dark:bg-[#252B38] overflow-hidden">
                        <div
                          className={`h-full transition-all duration-200 ${
                            item.error ? 'bg-rose-500' : 'bg-[#1A73E8]'
                          }`}
                          style={{ width: `${item.progress}%` }}
                        />
                      </div>
                    </div>
                  ))}
              </div>
              </div>
            </section>

            <div className="p-2.5 space-y-1 border-b border-[#E2E8F0] dark:border-[#272C36]">
              <button
                id="railIngestFilesBtn"
                type="button"
                onClick={() => {
                  setLeftCollapsed(false);
                  setMobileNavOpen(false);
                  setActiveIngestTab('files');
                  filePickerRef.current?.click();
                }}
                title="Upload PDF, Word, or Spreadsheet files"
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[#1E293B] dark:text-[#E2E8F0] hover:bg-white/80 dark:hover:bg-[#1E232D] transition-colors"
              >
                <svg className="w-4 h-4 text-[#0D9488] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="17 8 12 3 7 8" />
                  <line x1="12" y1="3" x2="12" y2="15" />
                </svg>
                <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>Upload &amp; Ingest Hub</span>
              </button>


            </div>

            <div className="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-1.5">
              <div
                className={`px-2 py-1 text-xs font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8] ${
                  leftCollapsed ? 'lg:hidden' : ''
                }`}
              >
                Recent Threads
              </div>
              <div id="recentThreadsList" className="space-y-1">
                {threads.map((t) => {
                  const active = t.id === activeThread?.id;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      data-thread-id={t.id}
                      onClick={() => {
                        setActiveThreadId(t.id);
                        setMobileNavOpen(false);
                      }}
                      title={t.title}
                      className={`thread-item-btn w-full text-left px-3 py-2 rounded-xl text-xs transition-colors flex items-center justify-between gap-2 ${
                        active
                          ? 'bg-white dark:bg-[#1E232D] font-semibold text-[#1A73E8] shadow-sm border border-[#E2E8F0] dark:border-[#2C3240]'
                          : 'text-[#334155] dark:text-[#CBD5E1] hover:bg-white/70 dark:hover:bg-[#1E232D]/70'
                      }`}
                    >
                      <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>{t.title}</span>
                      <span
                        className={`text-xs text-[#64748B] dark:text-[#94A3B8] shrink-0 ${
                          leftCollapsed ? 'lg:hidden' : ''
                        }`}
                      >
                        {t.updatedLabel || ''}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="p-2.5 border-t border-[#E2E8F0] dark:border-[#272C36] space-y-1">
              <button
                id="railAuthBtn"
                type="button"
                onClick={() => setActiveDrawer('auth')}
                title="Authentication & Bearer Session"
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[#334155] dark:text-[#CBD5E1] hover:bg-white/80 dark:hover:bg-[#1E232D] transition-colors"
              >
                <svg className="w-4 h-4 text-[#1A73E8] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                  <circle cx="12" cy="7" r="4" />
                </svg>
                <span id="railAuthLabel" className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>
                  {token ? userEmail || 'Authenticated' : 'Auth & Session'}
                </span>
              </button>

              <button
                id="railDiagBtn"
                type="button"
                onClick={() => setActiveDrawer('diag')}
                title="CORS & Latency Diagnostics"
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[#334155] dark:text-[#CBD5E1] hover:bg-white/80 dark:hover:bg-[#1E232D] transition-colors"
              >
                <svg className="w-4 h-4 text-[#9B72CB] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="2" y="3" width="20" height="14" rx="2" />
                  <line x1="8" y1="21" x2="16" y2="21" />
                  <line x1="12" y1="17" x2="12" y2="21" />
                </svg>
                <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>CORS &amp; Latency</span>
              </button>

              <button
                id="railPrintBtn"
                type="button"
                onClick={() => window.print()}
                title="Print or export conversation as PDF"
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[#334155] dark:text-[#CBD5E1] hover:bg-white/80 dark:hover:bg-[#1E232D] transition-colors"
              >
                <svg className="w-4 h-4 text-[#0D9488] shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <polyline points="6 9 6 2 18 2 18 9" />
                  <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
                  <rect x="6" y="14" width="12" height="8" />
                </svg>
                <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>Print Conversation</span>
              </button>
            </div>
          </aside>

          {/* 2. Center Conversational RAG Pane */}
          <main
            id="centerPane"
            className="flex-1 min-w-0 flex flex-col bg-[#F8FAFD] dark:bg-[#0F1115] lg:overflow-hidden"
          >
                        {/* Scrollable Conversation Feed */}
            <div
              ref={threadFeedRef}
              id="threadFeed"
              className="flex-1 min-h-0 overflow-y-auto px-4 sm:px-6 py-6 space-y-6"
            >
              <div className="max-w-4xl mx-auto space-y-6">
                {/* Dynamic Conversation Turns */}
                <div id="messagesContainer" className="space-y-5">
                  {!activeThread || activeThread.messages.length === 0 ? (
                    <div className="text-center py-10 px-4 rounded-3xl border border-dashed border-[#CBD5E1] dark:border-[#2C3240] bg-white/60 dark:bg-[#161920]/60">
                      <p className="text-xs font-medium">Start a grounded conversation</p>
                      <p className="text-xs text-[#64748B] dark:text-[#94A3B8] mt-1">
                        Ingest files, URLs, or raw text above and ask a question below.
                      </p>
                    </div>
                  ) : (
                    activeThread.messages.map((msg) => {
                      if (msg.role === 'user') {
                        return (
                          <div key={msg.id} className="card-enter print-avoid-break flex justify-end">
                            <div className="max-w-2xl rounded-3xl rounded-tr-lg bg-[#1A73E8] text-white px-4 py-3 text-sm shadow-card">
                              {msg.text}
                            </div>
                          </div>
                        );
                      }

                      const abstained = Boolean(msg.abstained);
                      const citations = msg.citations || [];
                      return (
                        <article
                          key={msg.id}
                          className={`card-enter print-avoid-break bg-white dark:bg-[#161920] border ${
                            abstained
                              ? 'border-amber-300 dark:border-amber-700'
                              : 'border-[#E2E8F0] dark:border-[#272C36]'
                          } rounded-3xl p-4 sm:p-5 shadow-card space-y-3`}
                        >
                          <div className="flex items-start gap-3">
                            <div
                              className={`w-8 h-8 rounded-2xl ${
                                abstained
                                  ? 'bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800'
                                  : 'bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240]'
                              } flex items-center justify-center shrink-0 mt-0.5`}
                            >
                              <BrandMark className="w-4 h-4" />
                            </div>

                            <div className="min-w-0 flex-1 space-y-2">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="text-sm font-semibold">Bintu RAG</span>
                                <span
                                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                                    abstained
                                      ? 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300'
                                      : 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                                  }`}
                                >
                                  {msg.confidence || (abstained ? 'Abstained' : 'Grounded')}
                                </span>
                              </div>

                              <div className="text-[15px] font-medium leading-relaxed text-[#1E293B] dark:text-[#E2E8F0]">
                                {renderFormattedAnswer(msg.answer || '', citations, (srcId, chkId) =>
                                  selectProvenance(srcId, chkId)
                                )}
                              </div>

                              {citations.length > 0 && (
                                <div className="flex flex-wrap gap-1.5 pt-2 border-t border-[#E2E8F0] dark:border-[#272C36]">
                                  {citations.map((c) => (
                                    <button
                                      key={`${msg.id}-${c.ref}-${c.chunkId}`}
                                      type="button"
                                      data-source-id={c.sourceId}
                                      data-chunk-id={c.chunkId}
                                      onClick={() => selectProvenance(c.sourceId, c.chunkId)}
                                      className="inspect-citation-chip inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl text-xs bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] border border-[#E2E8F0] dark:border-[#2C3240] transition-colors"
                                    >
                                      <span className="font-mono font-semibold text-[#1A73E8]">
                                        [{c.ref}]
                                      </span>
                                      <span className="font-medium truncate max-w-[180px]">
                                        {c.docName}
                                      </span>
                                      <span className="font-mono text-xs px-1.5 py-0.5 rounded bg-white dark:bg-[#161920] text-[#64748B]">
                                        {c.format}
                                      </span>
                                    </button>
                                  ))}
                                </div>
                              )}
                            </div>
                          </div>
                        </article>
                      );
                    })
                  )}
                </div>
              </div>
            </div>

            {/* Floating Composer Card */}
            <div
              id="composerBar"
              className="no-print shrink-0 px-4 sm:px-6 pt-2 pb-5"
            >
              <form
                id="composerForm"
                onSubmit={(e) => {
                  e.preventDefault();
                  const currentPrompt = prompt;
                  if (!currentPrompt.trim()) return;
                  setPrompt('');
                  if (promptInputRef.current) promptInputRef.current.style.height = 'auto';
                  void handleAskPrompt(currentPrompt);
                }}
                className="max-w-2xl mx-auto"
              >
                <div className="flex items-center gap-2.5 bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#CBD5E1]/80 dark:border-[#2E3646] focus-within:border-[#1A73E8] rounded-3xl px-4 py-2 shadow-md transition-colors">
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
                        const currentPrompt = prompt;
                        if (!currentPrompt.trim()) return;
                        setPrompt('');
                        if (promptInputRef.current) promptInputRef.current.style.height = 'auto';
                        void handleAskPrompt(currentPrompt);
                      }
                    }}
                    placeholder="Ask Bintu"
                    aria-label="Ask a question about your indexed documents"
                    className="flex-1 bg-transparent resize-none max-h-36 text-base leading-6 text-[#0F172A] dark:text-[#F1F5F9] placeholder-[#64748B] focus:outline-none py-2"
                  />
                  <button
                    id="sendPromptBtn"
                    type="submit"
                    disabled={sendingPrompt}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-[#1A73E8] hover:bg-[#155EC0] disabled:opacity-50 text-white text-[15px] font-medium leading-6 shrink-0 transition-colors"
                  >
                    <span>Ask</span>
                    <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <line x1="22" y1="2" x2="11" y2="13" />
                      <polygon points="22 2 15 22 11 13 2 9 22 2" />
                    </svg>
                  </button>
                </div>
                <p className="mt-2 text-center text-xs text-[#64748B] dark:text-[#94A3B8]">
                  Bintu can make mistakes.
                </p>
              </form>
            </div>
          </main>

          {/* 3. Right Provenance Inspector */}
          {rightCollapsed ? (
            <aside
              id="rightInspectorCollapsed"
              aria-label="Collapsed Provenance Inspector"
              className="no-print shrink-0 bg-white dark:bg-[#161920] border-t lg:border-t-0 lg:border-l border-[#E2E8F0] dark:border-[#272C36] flex lg:flex-col items-center justify-between lg:justify-start gap-3 px-3 py-2 lg:w-12 lg:py-3.5"
            >
              <button
                id="rightInspectorExpandBtn"
                type="button"
                onClick={() => setRightCollapsed(false)}
                title="Expand provenance inspector"
                aria-label="Expand provenance inspector"
                className="p-2 rounded-xl bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] text-[#334155] dark:text-[#CBD5E1] transition-colors shrink-0"
              >
                <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M15 18l-6-6 6-6" />
                </svg>
              </button>
              <button
                type="button"
                onClick={() => setRightCollapsed(false)}
                className="text-xs font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8] hover:text-[#1A73E8] transition-colors lg:[writing-mode:vertical-rl]"
              >
                Provenance
              </button>
            </aside>
          ) : (
            <aside
              id="rightInspector"
              aria-label="Provenance and Chunk Inspector"
              className="w-full lg:w-96 xl:w-[26rem] shrink-0 bg-white dark:bg-[#161920] border-t lg:border-t-0 lg:border-l border-[#E2E8F0] dark:border-[#272C36] flex flex-col lg:overflow-hidden print-section-break"
            >
              <div className="px-4 sm:px-5 py-3.5 border-b border-[#E2E8F0] dark:border-[#272C36] flex items-center justify-between gap-2 shrink-0">
                <div>
                  <h2 className="text-base font-semibold tracking-tight">Provenance Inspector</h2>
                  <p className="text-sm leading-relaxed text-[#64748B] dark:text-[#94A3B8]">
                    Format metadata, chunk spans, refresh &amp; citations
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    id="inspectorModeTag"
                    className="px-2.5 py-1 rounded-full text-xs font-mono bg-[#F0F4F9] dark:bg-[#1E232D] text-[#334155] dark:text-[#CBD5E1]"
                  >
                    Ready
                  </span>
                  <button
                    id="rightInspectorToggleBtn"
                    type="button"
                    onClick={() => setRightCollapsed(true)}
                    title="Collapse provenance inspector"
                    aria-label="Collapse provenance inspector"
                    className="no-print p-1.5 rounded-xl bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] text-[#475569] dark:text-[#94A3B8] transition-colors"
                  >
                    <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M9 18l6-6-6-6" />
                    </svg>
                  </button>
                </div>
              </div>

              <div id="inspectorBody" className="flex-1 min-h-0 overflow-y-auto p-4 sm:p-5 space-y-4">
                <div
                  id="activeChunkPanel"
                  className="print-avoid-break rounded-2xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] p-4 space-y-2.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wider text-[#1A73E8]">
                      Active Citation &amp; Metadata
                    </span>
                    <span
                      id="activeChunkScore"
                      className="font-mono text-xs px-2 py-0.5 rounded-full bg-[#1A73E8]/10 text-[#1A73E8]"
                    >
                      {activeChunk && typeof activeChunk.score === 'number'
                        ? `score ${activeChunk.score.toFixed(2)}`
                        : '—'}
                    </span>
                  </div>

                  <div
                    id="activeChunkMeta"
                    className="grid grid-cols-2 gap-2.5 text-sm leading-relaxed bg-white dark:bg-[#161920] border border-[#E2E8F0] dark:border-[#272C36] rounded-xl p-3"
                  >
                    <div>
                      <span className="text-[#64748B] dark:text-[#94A3B8] block">Source</span>
                      <span id="metaDocName" className="font-medium truncate block">
                        {activeSource ? activeSource.name : 'None'}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#64748B] dark:text-[#94A3B8] block">Format</span>
                      <span id="metaDocFormat" className="font-mono font-medium block">
                        {activeSource ? activeSource.format : '—'}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#64748B] dark:text-[#94A3B8] block">Locator</span>
                      <span id="metaChunkLocator" className="font-mono font-medium truncate block">
                        {activeChunk ? activeChunk.locator : '—'}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#64748B] dark:text-[#94A3B8] block">Chunk ID</span>
                      <span id="metaChunkId" className="font-mono font-medium truncate block">
                        {activeChunk ? activeChunk.id : '—'}
                      </span>
                    </div>
                  </div>

                  <div
                    id="activeChunkExcerpt"
                    className="text-sm leading-relaxed text-[#1E293B] dark:text-[#E2E8F0] bg-white dark:bg-[#161920] border border-[#E2E8F0] dark:border-[#272C36] rounded-xl p-3"
                  >
                    {activeChunk
                      ? activeChunk.text
                      : 'Click any citation badge ([S1]) in an answer card or choose a chunk below to inspect exact provenance.'}
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold tracking-wide text-[#334155] dark:text-[#CBD5E1]">
                      Ingested Sources
                    </h3>
                    <span id="sourceFilterLabel" className="text-sm text-[#64748B] dark:text-[#94A3B8]">
                      Files, URLs &amp; Text
                    </span>
                  </div>
                  <div id="indexedSourcesList" className="space-y-2">
                    {sources.length === 0 ? (
                      <p className="text-sm text-[#64748B] dark:text-[#94A3B8]">No sources ingested yet.</p>
                    ) : (
                      sources.map((src) => {
                        const isSelected = activeSource?.id === src.id;
                        return (
                          <div
                            key={src.id}
                            data-src-id={src.id}
                            onClick={() => selectProvenance(src.id, src.chunks[0]?.id ?? null)}
                            className={`inspector-src-card p-3 rounded-2xl border transition-colors cursor-pointer ${
                              isSelected
                                ? 'border-[#1A73E8] bg-[#1A73E8]/5 dark:bg-[#1A73E8]/15'
                                : 'border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] hover:border-[#94A3B8]'
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-sm font-semibold truncate">{src.name}</span>
                              <span className="font-mono text-xs px-2 py-0.5 rounded-full bg-white dark:bg-[#161920] border border-[#E2E8F0] dark:border-[#272C36] shrink-0">
                                {src.format}
                              </span>
                            </div>
                            <div className="flex items-center justify-between text-sm text-[#64748B] dark:text-[#94A3B8] mt-1">
                              <span>
                                {src.chunks.length} chunks · {formatBytes(src.sizeBytes || 0)}
                              </span>
                              <span>{src.uploadedAt || ''}</span>
                            </div>
                            <div className="no-print flex items-center justify-end gap-2 mt-2 pt-1.5 border-t border-[#E2E8F0]/70 dark:border-[#272C36]">
                              <button
                                type="button"
                                data-refresh-src={src.id}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  void refreshSource(src.id);
                                }}
                                className="refresh-src-btn text-xs font-medium text-[#1A73E8] hover:underline"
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

                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold tracking-wide text-[#334155] dark:text-[#CBD5E1]">
                      Chunks
                    </h3>
                    <span id="chunkCountLabel" className="font-mono text-sm text-[#64748B] dark:text-[#94A3B8]">
                      {activeSource?.chunks.length ?? 0} chunks
                    </span>
                  </div>
                  <div id="chunkListContainer" className="space-y-2">
                    {(activeSource?.chunks || []).map((chk, i) => {
                      const highlighted = activeChunk?.id === chk.id;
                      return (
                        <div
                          key={chk.id}
                          data-chk-id={chk.id}
                          onClick={() => activeSource && selectProvenance(activeSource.id, chk.id)}
                          className={`inspector-chk-card print-avoid-break p-3.5 rounded-2xl border text-sm leading-relaxed cursor-pointer transition-all ${
                            highlighted
                              ? 'chunk-active-highlight border-[#1A73E8]'
                              : 'border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] hover:border-[#94A3B8]'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span className="font-mono text-sm font-semibold text-[#1A73E8]">
                              #{i + 1} · {chk.locator}
                            </span>
                            <span className="font-mono text-sm text-[#64748B] dark:text-[#94A3B8]">
                              {typeof chk.score === 'number' ? chk.score.toFixed(2) : ''}
                            </span>
                          </div>
                          <p className="leading-relaxed text-[#1E293B] dark:text-[#E2E8F0]">{chk.text}</p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            </aside>
          )}
        </div>
      </div>

      {/* Drawer Backdrop */}
      {activeDrawer && (
        <div
          id="drawerBackdrop"
          onClick={() => setActiveDrawer(null)}
          className="no-print fixed inset-0 z-50 bg-slate-950/50 backdrop-blur-[1px]"
        />
      )}

      {/* Auth Sign-In / Sign-Up / Bearer Drawer */}
      <section
        id="authDrawer"
        aria-label="Authentication and Bearer Token Drawer"
        className={`no-print fixed top-0 right-0 bottom-0 z-50 w-full max-w-md bg-white dark:bg-[#161920] border-l border-[#E2E8F0] dark:border-[#272C36] shadow-float transition-transform duration-200 flex flex-col ${
          activeDrawer === 'auth' ? 'translate-x-0' : 'translate-x-full'
        }`}
      >
        <div className="px-5 py-4 border-b border-[#E2E8F0] dark:border-[#272C36] flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240] flex items-center justify-center">
              <BrandMark className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-semibold">Bintu Authentication</h2>
              <p className="text-xs text-[#64748B] dark:text-[#94A3B8]">
                Sign in or create an account via Bintu API
              </p>
            </div>
          </div>
          <button
            type="button"
            data-close-drawers
            onClick={() => setActiveDrawer(null)}
            className="p-2 rounded-xl hover:bg-[#F0F4F9] dark:hover:bg-[#1E232D] text-[#64748B]"
          >
            ✕
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          <div
            id="authSessionBanner"
            className="rounded-2xl p-3.5 text-xs bg-[#F0F4F9] dark:bg-[#1E232D] border border-[#E2E8F0] dark:border-[#2C3240]"
          >
            <div className="font-semibold">
              Session Status:{' '}
              <span
                id="authStateText"
                className={
                  token
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : 'text-amber-600 dark:text-amber-400'
                }
              >
                {token ? 'Authenticated Bearer Session' : 'Guest / Unauthenticated'}
              </span>
            </div>
            <div
              id="authUserMeta"
              className="text-xs text-[#64748B] dark:text-[#94A3B8] mt-1 font-mono break-all"
            >
              {token
                ? `${userEmail ? `${userEmail} · ` : ''}Token prefix: ${token.slice(0, 18)}…`
                : 'No active bearer token'}
            </div>
          </div>

          <form id="signInForm" onSubmit={(e) => void handleAuthSubmit(e)} className="space-y-3">
            <div className="flex items-center justify-between">
              <h3
                id="authFormHeading"
                className="text-xs font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]"
              >
                {authMode === 'signup' ? 'Create Bintu Account (Sign Up)' : 'Email & Password Sign In'}
              </h3>
              <button
                id="toggleAuthModeBtn"
                type="button"
                onClick={() => setAuthMode((m) => (m === 'signin' ? 'signup' : 'signin'))}
                className="text-xs font-medium text-[#1A73E8] hover:underline"
              >
                {authMode === 'signup' ? 'Have an account? Sign In' : 'Need an account? Sign Up'}
              </button>
            </div>

            <div>
              <label htmlFor="authEmailInput" className="block text-xs font-medium mb-1">
                Email
              </label>
              <input
                id="authEmailInput"
                type="email"
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
                placeholder="analyst@example.com"
                className="w-full px-3 py-2 rounded-xl text-xs bg-[#F8FAFD] dark:bg-[#12151C] border border-[#CBD5E1] dark:border-[#2E3646] focus:outline-none focus:border-[#1A73E8]"
              />
            </div>

            <div>
              <label htmlFor="authPasswordInput" className="block text-xs font-medium mb-1">
                Password
              </label>
              <input
                id="authPasswordInput"
                type="password"
                value={authPassword}
                onChange={(e) => setAuthPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full px-3 py-2 rounded-xl text-xs bg-[#F8FAFD] dark:bg-[#12151C] border border-[#CBD5E1] dark:border-[#2E3646] focus:outline-none focus:border-[#1A73E8]"
              />
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button
                id="signInSubmitBtn"
                type="submit"
                disabled={authBusy}
                className="flex-1 py-2 px-3 rounded-xl text-xs font-semibold bg-[#1A73E8] hover:bg-[#155EC0] disabled:opacity-50 text-white transition-colors"
              >
                {authMode === 'signup' ? 'Create Account' : 'Sign In'}
              </button>
              <button
                id="signOutBtn"
                type="button"
                onClick={() => void handleSignOut()}
                className="py-2 px-3 rounded-xl text-xs font-medium bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] transition-colors"
              >
                Sign Out
              </button>
            </div>
          </form>

          <div className="space-y-2.5 pt-3 border-t border-[#E2E8F0] dark:border-[#272C36]">
            <label
              htmlFor="manualBearerInput"
              className="block text-xs font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]"
            >
              Manual Bearer Token
            </label>
            <textarea
              id="manualBearerInput"
              rows={3}
              value={manualBearer}
              onChange={(e) => setManualBearer(e.target.value)}
              placeholder="eyJhbGciOiJIUzI1NiIs..."
              className="w-full px-3 py-2 rounded-xl text-xs font-mono bg-[#F8FAFD] dark:bg-[#12151C] border border-[#CBD5E1] dark:border-[#2E3646] focus:outline-none focus:border-[#1A73E8]"
            />
            <div className="flex items-center gap-2">
              <button
                id="saveBearerBtn"
                type="button"
                onClick={handleApplyBearer}
                className="px-3 py-1.5 rounded-xl text-xs font-medium bg-[#0D9488] hover:bg-[#0F766E] text-white transition-colors"
              >
                Apply Token
              </button>
              <button
                id="verifySessionBtn"
                type="button"
                onClick={() => void handleVerifySession()}
                className="px-3 py-1.5 rounded-xl text-xs font-medium bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] transition-colors"
              >
                Verify /session
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* CORS & Latency Diagnostics Drawer */}
      <section
        id="diagDrawer"
        aria-label="CORS and Latency Diagnostics Drawer"
        className={`no-print fixed top-0 right-0 bottom-0 z-50 w-full max-w-md bg-white dark:bg-[#161920] border-l border-[#E2E8F0] dark:border-[#272C36] shadow-float transition-transform duration-200 flex flex-col ${
          activeDrawer === 'diag' ? 'translate-x-0' : 'translate-x-full'
        }`}
      >
        <div className="px-5 py-4 border-b border-[#E2E8F0] dark:border-[#272C36] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold">CORS &amp; Latency Diagnostics</h2>
            <p className="text-xs text-[#64748B] dark:text-[#94A3B8]">
              Preflight probes, RTT timing &amp; Supabase reachability
            </p>
          </div>
          <button
            type="button"
            data-close-drawers
            onClick={() => setActiveDrawer(null)}
            className="p-2 rounded-xl hover:bg-[#F0F4F9] dark:hover:bg-[#1E232D] text-[#64748B]"
          >
            ✕
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          <div className="flex items-center gap-2">
            <button
              id="runDiagnosticsBtn"
              type="button"
              onClick={() => void runDiagnosticsProbe(apiBase)}
              className="flex-1 py-2 px-3 rounded-xl text-xs font-semibold bg-[#1A73E8] hover:bg-[#155EC0] text-white transition-colors"
            >
              Run Health &amp; CORS Probe
            </button>
            <button
              id="copyOriginBtn"
              type="button"
              onClick={handleCopyOrigin}
              className="py-2 px-3 rounded-xl text-xs font-medium bg-[#F0F4F9] hover:bg-[#E2E8F0] dark:bg-[#1E232D] dark:hover:bg-[#2A3140] transition-colors"
            >
              Copy Origin
            </button>
          </div>

          <div className="rounded-2xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] p-3.5 space-y-2 text-xs">
            <div className="flex justify-between gap-2">
              <span className="text-[#64748B] dark:text-[#94A3B8]">Page Origin</span>
              <span id="diagPageOrigin" className="font-mono font-medium break-all text-right">
                {window.location.origin || 'file://'}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-[#64748B] dark:text-[#94A3B8]">Target API</span>
              <span id="diagTargetApi" className="font-mono font-medium break-all text-right">
                {apiBase}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-[#64748B] dark:text-[#94A3B8]">Health Status</span>
              <span id="diagHealthStatus" className="font-mono font-medium">
                {diagnostics.healthStatus}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-[#64748B] dark:text-[#94A3B8]">OPTIONS Preflight</span>
              <span id="diagPreflightStatus" className="font-mono font-medium">
                {diagnostics.preflightStatus}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-[#64748B] dark:text-[#94A3B8]">Supabase Auth RTT</span>
              <span id="diagSupabaseStatus" className="font-mono font-medium">
                {diagnostics.supabaseStatus}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-[#64748B] dark:text-[#94A3B8]">Last Measured RTT</span>
              <span id="diagRttValue" className="font-mono font-medium">
                {diagnostics.rttMs !== null ? `${diagnostics.rttMs} ms` : '—'}
              </span>
            </div>
          </div>

          <div className="rounded-2xl border border-amber-300/70 dark:border-amber-700/60 bg-amber-50/70 dark:bg-amber-950/30 p-3.5 text-xs leading-relaxed text-amber-950 dark:text-amber-200 space-y-1.5">
            <div className="font-semibold">Quick Troubleshooting Notes</div>
            <p>
              • If preflight returns <code className="font-mono">400</code>, add your exact{' '}
              <code className="font-mono">scheme://host:port</code> origin to{' '}
              <code className="font-mono">CORS_ALLOWED_ORIGINS</code> in{' '}
              <code className="font-mono">.env</code> and restart Uvicorn.
            </p>
            <p>
              • If the backend is offline or unreachable, Bintu seamlessly runs in local/demo
              provenance mode so you can still test ingestion, citations, and printing.
            </p>
          </div>

          <div className="space-y-1.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#64748B] dark:text-[#94A3B8]">
              Recent Probe Log
            </h3>
            <pre
              id="diagLogOutput"
              className="text-xs font-mono bg-[#F8FAFD] dark:bg-[#12151C] border border-[#E2E8F0] dark:border-[#272C36] rounded-2xl p-3 max-h-48 overflow-auto whitespace-pre-wrap"
            >
              {diagnostics.logs.length > 0
                ? diagnostics.logs.join('\n')
                : 'No diagnostic probes run yet.'}
            </pre>
          </div>
        </div>
      </section>
    </div>
  );
}
