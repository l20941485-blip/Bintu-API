import type { Dispatch, FormEvent, SetStateAction } from 'react';
import { BrandMark } from './BrandMark';

export interface AuthDrawerProps {
  open: boolean;
  onClose: () => void;
  token: string;
  userEmail: string;
  authMode: 'signin' | 'signup';
  setAuthMode: Dispatch<SetStateAction<'signin' | 'signup'>>;
  authEmail: string;
  setAuthEmail: Dispatch<SetStateAction<string>>;
  authPassword: string;
  setAuthPassword: Dispatch<SetStateAction<string>>;
  manualBearer: string;
  setManualBearer: Dispatch<SetStateAction<string>>;
  authBusy: boolean;
  handleAuthSubmit: (e: FormEvent) => void | Promise<void>;
  handleSignOut: () => void | Promise<void>;
  handleApplyBearer: () => void;
  handleVerifySession: () => void | Promise<void>;
}

export function AuthDrawer({
  open,
  onClose,
  token,
  userEmail,
  authMode,
  setAuthMode,
  authEmail,
  setAuthEmail,
  authPassword,
  setAuthPassword,
  manualBearer,
  setManualBearer,
  authBusy,
  handleAuthSubmit,
  handleSignOut,
  handleApplyBearer,
  handleVerifySession,
}: AuthDrawerProps) {
  return (
    <section
      id="authDrawer"
      aria-label="Authentication and Bearer Token Drawer"
      className={`no-print fixed top-0 right-0 bottom-0 z-50 w-full max-w-md bg-surface border-l border-line shadow-float transition-transform duration-200 flex flex-col ${
        open ? 'translate-x-0' : 'translate-x-full'
      }`}
    >
      <div className="px-5 py-4 border-b border-line flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-surface-muted border border-line flex items-center justify-center">
            <BrandMark className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold">BintuAI Authentication</h2>
            <p className="text-xs text-ink-muted">
              Sign in or create an account via Bintu API
            </p>
          </div>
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

      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        <div
          id="authSessionBanner"
          className="rounded-2xl p-3.5 text-xs bg-surface-muted border border-line"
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
            className="text-xs text-ink-muted mt-1 font-mono break-all"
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
              className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
            >
              {authMode === 'signup' ? 'Create Bintu Account (Sign Up)' : 'Email & Password Sign In'}
            </h3>
            <button
              id="toggleAuthModeBtn"
              type="button"
              onClick={() => setAuthMode((m) => (m === 'signin' ? 'signup' : 'signin'))}
              className="text-xs font-medium text-accent hover:underline"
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
              className="w-full px-3 py-2 rounded-xl text-xs bg-canvas border border-line-strong focus:outline-none focus:border-accent"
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
              className="w-full px-3 py-2 rounded-xl text-xs bg-canvas border border-line-strong focus:outline-none focus:border-accent"
            />
          </div>

          <div className="flex items-center gap-2 pt-1">
            <button
              id="signInSubmitBtn"
              type="submit"
              disabled={authBusy}
              className="flex-1 py-2 px-3 rounded-xl text-xs font-semibold bg-accent hover:bg-accent-hover disabled:opacity-50 text-white transition-colors"
            >
              {authMode === 'signup' ? 'Create Account' : 'Sign In'}
            </button>
            <button
              id="signOutBtn"
              type="button"
              onClick={() => void handleSignOut()}
              className="py-2 px-3 rounded-xl text-xs font-medium bg-surface-muted hover:bg-line transition-colors"
            >
              Sign Out
            </button>
          </div>
        </form>

        <div className="space-y-2.5 pt-3 border-t border-line">
          <label
            htmlFor="manualBearerInput"
            className="block text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            Manual Bearer Token
          </label>
          <textarea
            id="manualBearerInput"
            rows={3}
            value={manualBearer}
            onChange={(e) => setManualBearer(e.target.value)}
            placeholder="eyJhbGciOiJIUzI1NiIs..."
            className="w-full px-3 py-2 rounded-xl text-xs font-mono bg-canvas border border-line-strong focus:outline-none focus:border-accent"
          />
          <div className="flex items-center gap-2">
            <button
              id="saveBearerBtn"
              type="button"
              onClick={handleApplyBearer}
              className="px-3 py-1.5 rounded-xl text-xs font-medium bg-success hover:bg-success-hover text-white transition-colors"
            >
              Apply Token
            </button>
            <button
              id="verifySessionBtn"
              type="button"
              onClick={() => void handleVerifySession()}
              className="px-3 py-1.5 rounded-xl text-xs font-medium bg-surface-muted hover:bg-line transition-colors"
            >
              Verify /session
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
