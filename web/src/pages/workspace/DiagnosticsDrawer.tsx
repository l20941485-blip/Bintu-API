import type { Dispatch, SetStateAction } from 'react';

export interface DiagnosticsDrawerProps {
  open: boolean;
  onClose: () => void;
  apiBase: string;
  setApiBase: Dispatch<SetStateAction<string>>;
  onApiBaseBlur: () => void;
  runDiagnosticsProbe: (base: string) => void | Promise<void>;
  handleCopyOrigin: () => void | Promise<void>;
  diagnostics: {
    healthStatus: string;
    preflightStatus: string;
    supabaseStatus: string;
    rttMs: number | null;
    logs: string[];
  };
}

export function DiagnosticsDrawer({
  open,
  onClose,
  apiBase,
  setApiBase,
  onApiBaseBlur,
  runDiagnosticsProbe,
  handleCopyOrigin,
  diagnostics,
}: DiagnosticsDrawerProps) {
  return (
    <section
      id="diagDrawer"
      aria-label="CORS and Latency Diagnostics Drawer"
      className={`no-print fixed top-0 right-0 bottom-0 z-50 w-full max-w-md bg-surface border-l border-line shadow-float transition-transform duration-200 flex flex-col ${
        open ? 'translate-x-0' : 'translate-x-full'
      }`}
    >
      <div className="px-5 py-4 border-b border-line flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold">CORS &amp; Latency Diagnostics</h2>
          <p className="text-xs text-ink-muted">
            Preflight probes, RTT timing &amp; Supabase reachability
          </p>
        </div>
        <button
          type="button"
          data-close-drawers
          onClick={onClose}
          className="p-2 rounded-xl hover:bg-surface-muted dark:hover:bg-surface-muted text-ink-muted"
        >
          ✕
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        <div className="space-y-1.5">
          <label
            htmlFor="apiBaseInput"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            Backend API base URL
          </label>
          <input
            id="apiBaseInput"
            type="text"
            value={apiBase}
            onChange={(e) => setApiBase(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') e.currentTarget.blur();
            }}
            onBlur={onApiBaseBlur}
            spellCheck={false}
            className="w-full rounded-xl border border-line bg-canvas px-3 py-2 text-xs font-mono text-ink focus:outline-none focus:border-accent"
          />
        </div>

        <div className="flex items-center gap-2">
          <button
            id="runDiagnosticsBtn"
            type="button"
            onClick={() => void runDiagnosticsProbe(apiBase)}
            className="flex-1 py-2 px-3 rounded-xl text-xs font-semibold bg-accent hover:bg-accent-hover text-white transition-colors"
          >
            Run Health &amp; CORS Probe
          </button>
          <button
            id="copyOriginBtn"
            type="button"
            onClick={handleCopyOrigin}
            className="py-2 px-3 rounded-xl text-xs font-medium bg-surface-muted hover:bg-line transition-colors"
          >
            Copy Origin
          </button>
        </div>

        <div className="rounded-2xl border border-line bg-canvas p-3.5 space-y-2 text-xs">
          <div className="flex justify-between gap-2">
            <span className="text-ink-muted">Page Origin</span>
            <span id="diagPageOrigin" className="font-mono font-medium break-all text-right">
              {window.location.origin || 'file://'}
            </span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-ink-muted">Target API</span>
            <span id="diagTargetApi" className="font-mono font-medium break-all text-right">
              {apiBase}
            </span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-ink-muted">Health Status</span>
            <span id="diagHealthStatus" className="font-mono font-medium">
              {diagnostics.healthStatus}
            </span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-ink-muted">OPTIONS Preflight</span>
            <span id="diagPreflightStatus" className="font-mono font-medium">
              {diagnostics.preflightStatus}
            </span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-ink-muted">Supabase Auth RTT</span>
            <span id="diagSupabaseStatus" className="font-mono font-medium">
              {diagnostics.supabaseStatus}
            </span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-ink-muted">Last Measured RTT</span>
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
          <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Recent Probe Log
          </h3>
          <pre
            id="diagLogOutput"
            className="text-xs font-mono bg-canvas border border-line rounded-2xl p-3 max-h-48 overflow-auto whitespace-pre-wrap"
          >
            {diagnostics.logs.length > 0
              ? diagnostics.logs.join('\n')
              : 'No diagnostic probes run yet.'}
          </pre>
        </div>
      </div>
    </section>
  );
}
