import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { supabase } from '../lib/supabase';

export function LoginPage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setInfo(null);
    setLoading(true);

    const apiBase = (import.meta.env.VITE_API_BASE_URL || window.location.origin).replace(/\/$/, '');
    const endpoint = mode === 'signup' ? '/api/v1/auth/signup' : '/api/v1/auth/signin';

    try {
      const response = await fetch(`${apiBase}${endpoint}`, {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email, password }),
      });

      const data = await response.json().catch(() => ({}));
      setLoading(false);

      if (!response.ok) {
        const message =
          typeof data?.detail === 'string'
            ? data.detail
            : data?.detail?.message ||
              (mode === 'signup' ? 'Unable to create account.' : 'Invalid email or password.');
        setError(message);
        return;
      }

      const accessToken = data?.access_token ?? data?.session?.access_token;
      const refreshToken = data?.refresh_token ?? data?.session?.refresh_token;

      if (!accessToken || !refreshToken) {
        setInfo(
          'Account created. Check your email inbox to confirm your address, then sign in.'
        );
        return;
      }

      const { error: sessionError } = await supabase.auth.setSession({
        access_token: accessToken,
        refresh_token: refreshToken,
      });

      if (sessionError) {
        setError(sessionError.message);
        return;
      }

      try {
        localStorage.setItem('bintu_rag_bearer_token', accessToken);
        localStorage.setItem('bintu_rag_user_email', email.trim());
      } catch {
        // ignore storage errors
      }
      navigate('/workspace', { replace: true });
    } catch {
      setLoading(false);
      setError('Unable to reach authentication service.');
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <h1 className="mb-2 text-2xl font-semibold text-slate-900">
        {mode === 'login' ? 'Sign in to Bintu' : 'Create your Bintu account'}
      </h1>
      <p className="mb-6 text-sm text-slate-600">
        {mode === 'login'
          ? 'Sign in to manage sources and query your knowledge base.'
          : 'Create an account to save sources and query your knowledge base.'}
      </p>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="email" className="mb-1 block text-sm text-slate-700">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2"
          />
        </div>

        <div>
          <label htmlFor="password" className="mb-1 block text-sm text-slate-700">
            Password
          </label>
          <input
            id="password"
            type="password"
            required
            minLength={6}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2"
          />
        </div>

        {info && (
          <p className="rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
            {info}
          </p>
        )}

        {error && (
          <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-md bg-slate-900 px-4 py-2 text-white disabled:opacity-60"
        >
          {loading
            ? mode === 'login'
              ? 'Signing in…'
              : 'Creating account…'
            : mode === 'login'
              ? 'Sign in'
              : 'Create account'}
        </button>
      </form>

      <div className="mt-4 text-center text-sm text-slate-600">
        {mode === 'login' ? (
          <button
            type="button"
            onClick={() => {
              setError(null);
              setInfo(null);
              setMode('signup');
            }}
            className="font-medium text-slate-900 underline"
          >
            Need an account? Sign up
          </button>
        ) : (
          <button
            type="button"
            onClick={() => {
              setError(null);
              setInfo(null);
              setMode('login');
            }}
            className="font-medium text-slate-900 underline"
          >
            Already have an account? Sign in
          </button>
        )}
      </div>
    </main>
  );
}
