import type { Dispatch, ReactNode, SetStateAction } from 'react';
import { BrandMark } from './BrandMark';
import { UserMenu } from './UserMenu';

export interface RailThread {
  id: string;
  title: string;
  updatedLabel?: string | null;
}

export interface LeftRailProps {
  leftCollapsed: boolean;
  setLeftCollapsed: Dispatch<SetStateAction<boolean>>;
  mobileNavOpen: boolean;
  handleNewThread: () => void;
  hubOpen: boolean;
  setHubOpen: Dispatch<SetStateAction<boolean>>;
  activeJobsCount: number;
  threads: RailThread[];
  activeThreadId: string | null;
  setActiveThreadId: (id: string) => void;
  setMobileNavOpen: (open: boolean) => void;
  canCopyConversation: boolean;
  onCopyConversation: () => void;
  token: string;
  userEmail: string;
  setActiveDrawer: (drawer: 'auth' | 'diag') => void;
  setSettingsOpen: (open: boolean) => void;
  toggleTheme: () => void;
  handleSignOut: () => void | Promise<void>;
  children: ReactNode;
}

export function LeftRail({
  leftCollapsed,
  setLeftCollapsed,
  mobileNavOpen,
  handleNewThread,
  hubOpen,
  setHubOpen,
  activeJobsCount,
  threads,
  activeThreadId,
  setActiveThreadId,
  setMobileNavOpen,
  canCopyConversation,
  onCopyConversation,
  token,
  userEmail,
  setActiveDrawer,
  setSettingsOpen,
  toggleTheme,
  handleSignOut,
  children,
}: LeftRailProps) {
  return (
    <aside
      id="leftRail"
      aria-label="Workspace Navigation"
      className={`no-print fixed lg:static inset-y-0 left-0 z-40 shrink-0 bg-surface-muted border-r border-line flex flex-col transition-all duration-200 ${
        leftCollapsed ? 'lg:w-[4.5rem]' : 'lg:w-80 xl:w-96'
      } w-72 ${mobileNavOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
    >
      <div
        className={`group hidden lg:flex items-center h-14 px-3 border-b border-line ${
          leftCollapsed ? 'justify-center' : 'justify-between'
        }`}
      >
        {leftCollapsed ? (
          <button
            type="button"
            onClick={() => setLeftCollapsed(false)}
            title="Expand rail ([)"
            aria-label="Expand left navigation rail"
            className="relative w-10 h-10 flex items-center justify-center rounded-xl hover:bg-white/70 dark:hover:bg-surface transition-colors"
          >
            <BrandMark className="w-8 h-8 transition-opacity group-hover:opacity-0" />
            <span className="absolute inset-0 flex items-center justify-center text-ink-soft opacity-0 group-hover:opacity-100 transition-opacity">
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M9 3v18" /></svg>
            </span>
          </button>
        ) : (
          <>
            <a href="#top" className="flex items-center gap-2.5 min-w-0">
              <BrandMark className="w-8 h-8 shrink-0" />
              <span className="font-semibold text-base leading-none tracking-tight truncate">Bintu</span>
            </a>
            <button
              id="collapseRailBtn"
              type="button"
              onClick={() => setLeftCollapsed(true)}
              title="Collapse rail ([)"
              aria-label="Collapse left navigation rail"
              className="p-2 rounded-xl hover:bg-white/70 dark:hover:bg-surface text-ink-muted transition-colors shrink-0"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M9 3v18" /></svg>
            </button>
          </>
        )}
      </div>

      <div className="p-3 border-b border-line flex items-center justify-between gap-2">
        <button
          id="newThreadBtn"
          aria-label="New thread"
          title="New thread"
          type="button"
          onClick={handleNewThread}
          className="flex-1 inline-flex items-center justify-center gap-2 px-3 py-2 rounded-2xl bg-white dark:bg-surface-muted hover:bg-[#F8FAFC] dark:hover:bg-[#262C39] border border-line text-xs font-semibold shadow-sm transition-colors"
        >
          <svg className="w-4 h-4 text-accent shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>New Thread</span>
        </button>
      </div>

                  <div className="p-2.5 border-b border-line">
        <button
          id="ingestHubToggleBtn"
          type="button"
          aria-expanded={hubOpen && !leftCollapsed}
          aria-controls="ingestionHubPanel"
          onClick={() => {
            if (leftCollapsed) {
              setLeftCollapsed(false);
              setHubOpen(true);
            } else {
              setHubOpen((open) => !open);
            }
          }}
          title="Upload files, URLs or raw text"
          aria-label="Upload and ingest hub"
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-ink hover:bg-white/80 dark:hover:bg-surface-muted transition-colors"
        >
          <svg className="w-4 h-4 text-success shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="17 8 12 3 7 8" />
            <line x1="12" y1="3" x2="12" y2="15" />
          </svg>
          <span className={`flex-1 text-left truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>Upload &amp; Ingest Hub</span>
          {activeJobsCount > 0 && (
            <span
              className={`font-mono text-xs px-1.5 py-0.5 rounded-full bg-accent/12 text-accent ${
                leftCollapsed ? 'lg:hidden' : ''
              }`}
            >
              {activeJobsCount}
            </span>
          )}
          <svg
            className={`w-3.5 h-3.5 shrink-0 transition-transform ${hubOpen ? 'rotate-180' : ''} ${
              leftCollapsed ? 'lg:hidden' : ''
            }`}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <polyline points="6 9 12 15 18 9" />
          </svg>
        </button>
      </div>

      {children}

      <div className="flex-1 min-h-0 overflow-y-auto p-2.5 space-y-1.5">
        <div
          className={`px-2 py-1 text-xs font-semibold uppercase tracking-wider text-ink-muted ${
            leftCollapsed ? 'lg:hidden' : ''
          }`}
        >
          Recent Threads
        </div>
        <div id="recentThreadsList" className="space-y-1">
          {threads.map((t) => {
            const active = t.id === activeThreadId;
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
                    ? 'bg-white dark:bg-surface-muted font-semibold text-accent shadow-sm border border-line'
                    : 'text-ink-soft hover:bg-white/70 dark:hover:bg-surface-muted/70'
                }`}
              >
                <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>{t.title}</span>
                <span
                  className={`text-xs text-ink-muted shrink-0 ${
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

      <div className="p-2.5 border-t border-line space-y-1">

        <button
          id="railPrintBtn"
          type="button"
          onClick={() => window.print()}
          title="Print or export conversation as PDF"
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-ink-soft hover:bg-white/80 dark:hover:bg-surface-muted transition-colors"
        >
          <svg className="w-4 h-4 text-success shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="6 9 6 2 18 2 18 9" />
            <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" />
            <rect x="6" y="14" width="12" height="8" />
          </svg>
          <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>Print Conversation</span>
        </button>

        <button
          id="railCopyBtn"
          type="button"
          disabled={!canCopyConversation}
          onClick={onCopyConversation}
          title="Copy conversation with citations as Markdown"
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-ink-soft hover:bg-white/80 dark:hover:bg-surface-muted disabled:opacity-50 transition-colors"
        >
          <svg className="w-4 h-4 text-success shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect x="9" y="9" width="13" height="13" rx="2" />
            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
          </svg>
          <span className={`truncate ${leftCollapsed ? 'lg:hidden' : ''}`}>Copy Conversation</span>
        </button>

        <div className="pt-1 mt-1 border-t border-line">
        <UserMenu
          signedIn={Boolean(token)}
          email={userEmail}
          collapsed={leftCollapsed}
          onSignIn={() => setActiveDrawer('auth')}
          onSettings={() => setSettingsOpen(true)}
          onDiagnostics={() => setActiveDrawer('diag')}
          onToggleTheme={toggleTheme}
          onSignOut={() => void handleSignOut()}
        />
        </div>
      </div>
    </aside>
  );
}
