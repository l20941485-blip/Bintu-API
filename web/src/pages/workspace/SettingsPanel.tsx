import { useEffect, useState } from 'react';
import { Input } from '../../components/common/Input';
import { Badge } from '../../components/common/Badge';
import { Button } from '../../components/common/Button';
import { getApiBaseUrl, getStoredApiKey, setStoredApiKey } from '../../api/client';
import { supabase } from '../../lib/supabase';
import { signOutEverywhere } from '../../lib/signOut';

interface SettingsPanelProps {
  onClose: () => void;
}

export function SettingsPanel({ onClose }: SettingsPanelProps) {
  const [apiKeyInput, setApiKeyInput] = useState<string>(() => getStoredApiKey() ?? '');
  const [hasStoredKey, setHasStoredKey] = useState<boolean>(() => Boolean(getStoredApiKey()));
  const [sessionEmail, setSessionEmail] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const apiBaseUrl = getApiBaseUrl();
  const isConnected = hasStoredKey || Boolean(sessionEmail);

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
      className="fixed inset-0 z-[70] flex items-center justify-center p-4"
    >
      <div className="absolute inset-0 bg-black/40" onClick={onClose} aria-hidden="true" />
      <div className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-[#E2E8F0] bg-white p-6 shadow-xl dark:border-[#2C3240] dark:bg-[#161920]">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-[#1E293B] dark:text-[#E2E8F0]">Settings</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="rounded-md px-2 py-1 text-[#64748B] hover:bg-black/5 dark:text-[#94A3B8] dark:hover:bg-white/10"
          >
            ✕
          </button>
        </div>

        <div className="mb-5 flex items-center gap-3">
          <span className="text-sm font-medium text-[#64748B] dark:text-[#94A3B8]">Status:</span>
          <Badge variant={isConnected ? 'success' : 'neutral'}>
            {hasStoredKey
              ? 'Connected (X-API-Key)'
              : sessionEmail
                ? `Connected (${sessionEmail})`
                : 'Not connected'}
          </Badge>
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
            {sessionEmail && (
              <Button type="button" size="sm" variant="secondary" onClick={handleSignOut}>
                Sign out
              </Button>
            )}
          </div>
        </form>

        {statusMessage && (
          <p className="mt-3 text-sm text-emerald-700 dark:text-emerald-400">{statusMessage}</p>
        )}

        <p className="mt-5 text-xs leading-relaxed text-[#64748B] dark:text-[#94A3B8]">
          Requests use your active session token or X-API-Key against the FastAPI backend under
          /api/v1/. Server-side service keys never run in the browser.
        </p>
      </div>
    </div>
  );
}
