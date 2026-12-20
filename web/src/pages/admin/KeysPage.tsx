import { useState } from 'react';
import { AdminNav } from './AdminNav';
import { describeAdminError } from '../../api/admin';
import { useAdminKeys, useCreateAdminKey, useRevokeAdminKey } from '../../hooks/useAdminKeys';

const fmt = (iso: string | null) => (iso ? iso.slice(0, 10) : 'Never');

export function KeysPage() {
  const [orgId, setOrgId] = useState('');
  const org = orgId.trim() || null;
  const keys = useAdminKeys(org);
  const create = useCreateAdminKey(org);
  const revoke = useRevokeAdminKey(org);
  const [name, setName] = useState('');
  const [scopes, setScopes] = useState('');
  const [secret, setSecret] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const error = keys.error ?? create.error ?? revoke.error;
  const active = (keys.data ?? []).filter((k) => !k.revokedAt);

  function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    const list = scopes.split(',').map((s) => s.trim()).filter(Boolean);
    create.mutate(
      { name: name.trim(), scopes: list },
      {
        onSuccess: (created) => {
          setSecret(created.secret);
          setCopied(false);
          setName('');
          setScopes('');
        },
      }
    );
  }

  async function copySecret() {
    if (!secret) return;
    await navigator.clipboard.writeText(secret);
    setCopied(true);
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <AdminNav />
      <h1 className="text-xl font-semibold">API keys</h1>

      <label className="block text-xs">
        Organization ID (leave empty for personal keys)
        <input
          className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
          value={orgId}
          onChange={(e) => setOrgId(e.target.value)}
        />
      </label>

      {error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {describeAdminError(error)}
        </p>
      ) : null}

      {secret ? (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          <p className="font-medium">Copy this key now. It will not be shown again.</p>
          <code className="mt-2 block break-all rounded bg-white p-2">{secret}</code>
          <div className="mt-3 flex gap-2">
            <button type="button" onClick={copySecret} className="rounded-lg border px-3 py-1.5">
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button type="button" onClick={() => setSecret(null)} className="rounded-lg border px-3 py-1.5">
              Done
            </button>
          </div>
        </div>
      ) : null}

      <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-3">
        <label className="text-xs">
          Name
          <input
            required
            maxLength={100}
            className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="text-xs">
          Scopes (comma separated)
          <input
            className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={scopes}
            onChange={(e) => setScopes(e.target.value)}
            placeholder="read"
          />
        </label>
        <button
          type="submit"
          disabled={create.isPending || !name.trim()}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50"
        >
          {create.isPending ? 'Creating…' : 'Create key'}
        </button>
      </form>

      {keys.isLoading ? <p className="text-sm text-slate-500">Loading keys…</p> : null}
      {keys.data && active.length === 0 ? (
        <p className="text-sm text-slate-500">No active keys yet.</p>
      ) : null}

      {active.length > 0 ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase text-slate-500">
            <tr>
              <th className="py-2">Name</th>
              <th>Scopes</th>
              <th>Created</th>
              <th>Last used</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {active.map((key) => (
              <tr key={key.id} className="border-t">
                <td className="py-2 font-medium">{key.name}</td>
                <td>{key.scopes.join(', ') || '—'}</td>
                <td>{fmt(key.createdAt)}</td>
                <td>{fmt(key.lastUsedAt)}</td>
                <td className="text-right">
                  <button
                    type="button"
                    disabled={revoke.isPending}
                    onClick={() => {
                      if (window.confirm(`Revoke "${key.name}"? Apps using it will stop working.`)) {
                        revoke.mutate(key.id);
                      }
                    }}
                    className="text-red-600 hover:underline disabled:opacity-50"
                  >
                    Revoke
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
    </main>
  );
}
