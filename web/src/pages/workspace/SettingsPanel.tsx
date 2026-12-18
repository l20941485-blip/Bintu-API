import { useEffect, useState } from 'react';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Button } from '../../components/common/Button';
import { getApiBaseUrl, getStoredApiKey, setStoredApiKey } from '../../api/client';
import { supabase } from '../../lib/supabase';
import { signOutEverywhere } from '../../lib/signOut';

interface SettingsPanelProps {
  onClose: () => void;
  onToggleTheme: () => void;
}

type SettingsTab = 'account' | 'appearance' | 'connection';

const TABS: { id: SettingsTab; label: string; hint: string }[] = [
  { id: 'account', label: 'Account', hint: 'Sign-in and session' },
  { id: 'appearance', label: 'Appearance', hint: 'Theme' },
  { id: 'connection', label: 'Connection', hint: 'API base and key' },
];

const sectionTitle = 'text-base font-semibold text-[#1E293B] dark:text-[#E2E8F0]';
const sectionHint = 'mt-1 text-xs leading-relaxed text-[#64748B] dark:text-[#94A3B8]';

export function SettingsPanel({ onClose, onToggleTheme }: SettingsPanelProps) {
  const [tab, setTab] = useState<SettingsTab>('account');
  const [apiKeyInput, setApiKeyInput] = useState<string>(() => getStoredApiKey() ?? '');
  const [hasStoredKey, setHasStoredKey] = useState<boolean>(() => Boolean(getStoredApiKey()));
  const [sessionEmail, setSessionEmail] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const apiBaseUrl = getApiBaseUrl();
  const isConnected = hasStoredKey || Boolean(sessionEmail);
  const statusLabel = hasStoredKey
    ? 'Connected (X-API-Key)'
    : sessionEmail
      ? `Connected (${sessionEmail})`
      : 'Not connected';

  useEffect(() => {
    let active = true;
    supabase.auth.getSession().then(({ data }) => {
      if (active) setSessionEmail(data.session?.user?.email ?? null);
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  function handleSaveApiKey(event: React.FormEvent) {
    event.preventDefault();
    const trimmed = apiKeyInput.trim();
    setStoredApiKey(trimmed || null);
    setHasStoredKey(Boolean(trimmed));
    setStatusMessage(
      trimmed
        ? 'API key saved for this browser session.'
        : 'API key cleared; falling back to active sign-in session.'
    );
  }

  async function handleSignOut() {
    await signOutEverywhere();
    setSessionEmail(null);
    setApiKeyInput('');
    setHasStoredKey(false);
    onClose();
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Settings"
      className="fixed inset-0 z-[70] flex items-center justify-center p-3 sm:p-6"
    >
      <div className="absolute inset-0 bg-black/40" onClick={onClose} aria-hidden="true" />
      <div className="relative flex h-[min(42rem,92vh)] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-xl dark:border-[#2C3240] dark:bg-[#161920] md:flex-row">
        <nav
          role="tablist"
          aria-label="Settings sections"
          aria-orientation="vertical"
          className="flex shrink-0 gap-1 overflow-x-auto border-b border-[#E2E8F0] bg-[#F8FAFD] p-2 dark:border-[#272C36] dark:bg-[#12151C] md:w-56 md:flex-col md:overflow-visible md:border-b-0 md:border-r md:p-3"
        >
          <h2 className="hidden px-2 pb-2 pt-1 text-lg font-semibold text-[#1E293B] dark:text-[#E2E8F0] md:block">
            Settings
          </h2>
          {TABS.map((t) => {
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                id={`settings-tab-${t.id}`}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls={`settings-panel-${t.id}`}
                onClick={() => setTab(t.id)}
                className={`shrink-0 rounded-xl px-3 py-2 text-left text-sm transition-colors ${
                  active
                    ? 'bg-white font-semibold text-[#1A73E8] shadow-sm dark:bg-[#1E232D]'
                    : 'font-medium text-[#475569] hover:bg-white/70 dark:text-[#94A3B8] dark:hover:bg-[#1E232D]/70'
                }`}
              >
                <span className="block">{t.label}</span>
                <span className="hidden text-xs font-normal text-[#64748B] dark:text-[#94A3B8] md:block">{t.hint}</span>
              </button>
            );
          })}
        </nav>

        <div className="relative flex min-h-0 flex-1 flex-col">
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="absolute right-3 top-3 rounded-md px-2 py-1 text-[#64748B] hover:bg-black/5 dark:text-[#94A3B8] dark:hover:bg-white/10"
          >
            ✕
          </button>

          <div
            id={`settings-panel-${tab}`}
            role="tabpanel"
            aria-labelledby={`settings-tab-${tab}`}
            className="min-h-0 flex-1 overflow-y-auto p-6 pr-12"
          >
            {tab === 'account' && (
              <div className="space-y-5">
                <div>
                  <h3 className={sectionTitle}>Account</h3>
                  <p className={sectionHint}>How you are signed in to Bintu.</p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-medium text-[#64748B] dark:text-[#94A3B8]">Status:</span>
                  <Badge variant={isConnected ? 'success' : 'neutral'}>{statusLabel}</Badge>
                </div>
                <p className="text-sm text-[#334155] dark:text-[#CBD5E1]">
                  {sessionEmail
                    ? `Signed in as ${sessionEmail}.`
                    : hasStoredKey
                      ? 'Using an API key from the Connection tab. You are not signed in with an account.'
                      : 'You are not signed in.'}
                </p>
                {sessionEmail && (
                  <Button type="button" size="sm" variant="secondary" onClick={handleSignOut}>
                    Sign out
                  </Button>
                )}
              </div>
            )}

            {tab === 'appearance' && (
              <div className="space-y-5">
                <div>
                  <h3 className={sectionTitle}>Appearance</h3>
                  <p className={sectionHint}>Switch between the light and dark theme.</p>
                </div>
                <Button type="button" size="sm" variant="secondary" onClick={onToggleTheme}>
                  Toggle theme
                </Button>
              </div>
            )}

            {tab === 'connection' && (
              <div className="space-y-5">
                <div>
                  <h3 className={sectionTitle}>Connection</h3>
                  <p className={sectionHint}>
                    Requests use your active session token or an X-API-Key against the FastAPI backend under
                    /api/v1/. Server-side service keys never run in the browser.
                  </p>
                </div>
                <form onSubmit={handleSaveApiKey} className="space-y-4">
                  <Input label="API base URL" value={apiBaseUrl} disabled />
                  <Input
                    label="API key (X-API-Key)"
                    value={apiKeyInput}
                    onChange={(event) => setApiKeyInput(event.target.value)}
                    placeholder="Optional service or user API key"
                    type="password"
                  />
                  <div className="flex flex-wrap items-center gap-3">
                    <Button type="submit" size="sm">
                      Save API key
                    </Button>
                    {hasStoredKey && (
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          setApiKeyInput('');
                          setStoredApiKey(null);
                          setHasStoredKey(false);
                          setStatusMessage('API key cleared.');
                        }}
                      >
                        Clear key
                      </Button>
                    )}
                  </div>
                </form>
                {statusMessage && (
                  <p className="text-sm text-emerald-700 dark:text-emerald-400">{statusMessage}</p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
