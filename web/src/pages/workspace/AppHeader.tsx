import { BrandMark } from './BrandMark';

export interface AppHeaderProps {
  toggleLeftRail: () => void;
  toggleTheme: () => void;
  statusText: string;
  statusDotClass: string;
  rttMs: number | null;
  hasToken: boolean;
  onOpenDiagnostics: () => void;
  onOpenAuth: () => void;
}

export function AppHeader({
  toggleLeftRail,
  toggleTheme,
  statusText,
  statusDotClass,
  rttMs,
  hasToken,
  onOpenDiagnostics,
  onOpenAuth,
}: AppHeaderProps) {
  return (
    <header
      id="topHeader"
      className="sticky top-0 z-30 shrink-0 bg-white/90 dark:bg-surface/90 backdrop-blur-md border-b border-line px-3 sm:px-5 py-2.5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2 sm:gap-3 min-w-0">
          <button
            id="leftRailToggleBtn"
            type="button"
            onClick={toggleLeftRail}
            title="Toggle left navigation rail ([ or Ctrl/Cmd+B)"
            aria-label="Toggle left navigation rail"
            className="no-print p-2.5 rounded-xl bg-surface-muted hover:bg-line text-ink-soft transition-colors shrink-0"
          >
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="3" width="18" height="18" rx="2" />
              <path d="M9 3v18" />
            </svg>
          </button>

          <a href="#top" className="flex items-center gap-2.5 min-w-0 group">
            <div className="w-9 h-9 rounded-2xl bg-surface-muted border border-line flex items-center justify-center shrink-0 group-hover:scale-[1.03] transition-transform">
              <BrandMark className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-sm sm:text-base tracking-tight truncate">
                  BintuAI
                </span>
              </div>
            </div>
          </a>
        </div>

        <div className="flex-1 flex flex-wrap items-center justify-center gap-2">
          <button
            id="statusPillBtn"
            type="button"
            onClick={onOpenDiagnostics}
            title="Open CORS & Latency Diagnostics"
            aria-label={`Connection status: ${statusText}. Open diagnostics`}
            className="no-print inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium bg-surface-muted border border-line hover:border-accent/50 transition-colors"
          >
            <span id="statusDot" className={`w-2 h-2 rounded-full ${statusDotClass}`} />
            <span id="statusLabel" className="hidden md:inline">{statusText}</span>
            <span id="statusLatency" className="hidden md:inline font-mono text-xs text-ink-muted">
              {rttMs !== null ? `${rttMs}ms` : '—'}
            </span>
          </button>

        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!hasToken && (
            <button
              id="openAuthBtn"
              type="button"
              onClick={onOpenAuth}
              className="no-print inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-accent hover:bg-accent-hover text-white shadow-sm transition-colors"
            >
              Sign in
            </button>
          )}

          <button
            id="printWorkspaceBtn"
            type="button"
            onClick={() => window.print()}
            title="Print or Save Thread & Provenance as PDF"
            aria-label="Print or save as PDF"
            className="no-print inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-surface-muted hover:bg-line border border-line text-ink-soft transition-colors"
          >
            <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <polyline points="6 9 6 2 18 2 18 9" />
              <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
              <rect x="6" y="14" width="12" height="8" />
            </svg>
            <span className="hidden sm:inline">Print / PDF</span>
          </button>

          <button
            id="themeToggleBtn"
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle light or dark mode"
            title="Toggle light or dark mode"
            className="no-print p-2 rounded-xl bg-surface-muted hover:bg-line border border-line transition-colors"
          >
            <svg className="w-4 h-4 hidden dark:block text-amber-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
            </svg>
            <svg className="w-4 h-4 block dark:hidden text-ink-soft" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
            </svg>
          </button>
        </div>
      </div>
    </header>
  );
}
