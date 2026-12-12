import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Input } from '../components/common/Input';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import {
  clearStoredAuthState,
  getApiBaseUrl,
  getStoredApiKey,
  setStoredApiKey,
} from '../api/client';
import { supabase } from '../lib/supabase';
import { queryClient } from '../lib/queryClient';

export function SettingsPage() {
  const navigate = useNavigate();
  const [apiKeyInput, setApiKeyInput] = useState<string>(() => getStoredApiKey() ?? '');
  const [hasStoredKey, setHasStoredKey] = useState<boolean>(() => Boolean(getStoredApiKey()));
  const [sessionEmail, setSessionEmail] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const apiBaseUrl = getApiBaseUrl();

  useEffect(() => {
    let active = true;
    supabase.auth.getSession().then(({ data }) => {
      if (active) {
        setSessionEmail(data.session?.user?.email ?? null);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const isConnected = hasStoredKey || Boolean(sessionEmail);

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
    clearStoredAuthState();
    await supabase.auth.signOut().catch(() => {});
    queryClient.clear();
    setSessionEmail(null);
    setApiKeyInput('');
    setHasStoredKey(false);
    navigate('/login', { replace: true });
  }

  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-slate-800 mb-6">Settings</h1>

      <div className="space-y-8">
        <section className="p-6 border border-slate-200 rounded-lg">
          <h2 className="text-lg font-semibold text-slate-800 mb-4">API Connection</h2>

          <div className="flex items-center gap-3 mb-6">
            <span className="text-sm font-medium text-slate-600">Status:</span>
            <Badge variant={isConnected ? 'success' : 'neutral'}>
              {hasStoredKey
                ? 'Connected (X-API-Key)'
                : sessionEmail
                  ? `Connected (${sessionEmail})`
                  : 'Not connected'}
            </Badge>
          </div>

          <form onSubmit={handleSaveApiKey} className="space-y-4">
            <Input
              label="API base URL"
              value={apiBaseUrl}
              disabled
              aria-describedby="api-url-help"
            />
            <Input
              label="API key (X-API-Key)"
              value={apiKeyInput}
              onChange={(event) => setApiKeyInput(event.target.value)}
              placeholder="Optional service or user API key"
              type="password"
              aria-describedby="api-key-help"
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
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={handleSignOut}
                >
                  Sign out
                </Button>
              )}
            </div>
          </form>

          {statusMessage && (
            <p className="mt-3 text-sm text-emerald-700">{statusMessage}</p>
          )}

          <div className="mt-4 p-3 rounded-lg bg-slate-50 border border-slate-200">
            <p id="api-url-help" className="text-sm text-slate-600">
              Requests use your active session token or X-API-Key against the FastAPI backend. Server-side service keys never run in the browser.
            </p>
          </div>
        </section>

        <section className="p-6 border border-slate-200 rounded-lg">
          <h2 className="text-lg font-semibold text-slate-800 mb-2">Backend Integration</h2>
          <p className="text-sm text-slate-600 leading-relaxed">
            Source ingestion, document indexing, and question answering connect directly to the FastAPI backend endpoints under <code className="text-slate-800">/api/v1/</code>.
          </p>
        </section>
      </div>
    </div>
  );
}
