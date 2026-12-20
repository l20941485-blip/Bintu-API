import { useEffect, useState, type ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { acceptAdminInvite, describeAdminError } from '../api/admin';
import { ApiError } from '../api/client';

const PENDING_KEY = 'bintu_pending_invite';
const TOKEN_RE = /^[A-Za-z0-9_-]{20,200}$/;
const readHash = () => {
  const h = window.location.hash.replace(/^#/, '').trim();
  return TOKEN_RE.test(h) ? h : '';
};

export function CaptureInviteToken({ children }: { children: ReactNode }) {
  const hash = readHash();
  if (hash) {
    try {
      window.sessionStorage.setItem(PENDING_KEY, hash);
    } catch {
      // ignore storage errors
    }
  }
  return <>{children}</>;
}

export function AcceptInvitePage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [token] = useState(() => readHash() || window.sessionStorage.getItem(PENDING_KEY) || '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [spent, setSpent] = useState(false);

  useEffect(() => {
    if (readHash()) window.history.replaceState(null, '', window.location.pathname);
  }, []);

  async function accept() {
    setBusy(true);
    setError(null);
    try {
      await acceptAdminInvite(token);
      window.sessionStorage.removeItem(PENDING_KEY);
      await qc.invalidateQueries({ queryKey: ['admin', 'organizations'] });
      navigate('/admin/members', { replace: true });
    } catch (e) {
      if (e instanceof ApiError && e.code === 'invite_invalid') {
        window.sessionStorage.removeItem(PENDING_KEY);
        setSpent(true);
      }
      setError(describeAdminError(e));
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-md space-y-4 p-6 text-slate-900 dark:text-slate-100">
      <h1 className="text-xl font-semibold">Join organization</h1>
      {token.length < 20 || spent ? (
        <p className="text-sm text-slate-500">
          {spent
            ? 'This invite was already used or has expired. If you already joined, open Members.'
            : 'This invite link is incomplete. Ask for a new one.'}{' '}
          <Link to="/admin/members" className="text-blue-600 hover:underline">
            Go to Members
          </Link>
        </p>
      ) : (
        <>
          <p className="text-sm">
            You were invited to an organization. Accept with the account whose email matches the invite.
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={accept}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            {busy ? 'Joining…' : 'Accept invite'}
          </button>
        </>
      )}
      {error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {error}
        </p>
      ) : null}
    </main>
  );
}
