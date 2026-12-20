import { useState } from 'react';
import { describeAdminError, INVITE_ROLES, type InviteRole } from '../../api/admin';
import { useAdminInvites, useCreateInvite, useRevokeInvite } from '../../hooks/useAdminInvites';

const day = (iso: string | null) => (iso ? iso.slice(0, 10) : '—');

export function InvitesPanel({ organizationId }: { organizationId: string }) {
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<InviteRole>('member');
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const invites = useAdminInvites(organizationId);
  const create = useCreateInvite(organizationId);
  const revoke = useRevokeInvite(organizationId);
  const error = invites.error ?? create.error ?? revoke.error;

  return (
    <section className="space-y-3">
      <h2 className="text-base font-semibold">Invite someone</h2>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setCopied(false);
          create.mutate(
            { email, role },
            {
              onSuccess: (inv) => {
                setLink(`${window.location.origin}/invite#${inv.token}`);
                setEmail('');
              },
            }
          );
        }}
      >
        <label className="text-xs">
          Email
          <input
            type="email"
            required
            className="mt-1 block w-64 rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label className="text-xs">
          Role
          <select
            className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={role}
            onChange={(e) => setRole(e.target.value as InviteRole)}
          >
            {INVITE_ROLES.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </label>
        <button
          type="submit"
          disabled={create.isPending}
          className="rounded-lg bg-blue-600 px-3 py-2 text-sm text-white disabled:opacity-50"
        >
          Create invite
        </button>
      </form>

      {link ? (
        <div className="space-y-2 rounded-lg border p-3 text-sm">
          <p>Send this link to the invitee. It is shown only once and works only for the invited email.</p>
          <input
            readOnly
            value={link}
            onFocus={(e) => e.target.select()}
            className="w-full rounded border px-2 py-1 font-mono text-xs dark:bg-slate-900"
          />
          <button
            type="button"
            className="text-blue-600 hover:underline"
            onClick={() => navigator.clipboard.writeText(link).then(() => setCopied(true))}
          >
            {copied ? 'Copied' : 'Copy link'}
          </button>
        </div>
      ) : null}

      {error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {describeAdminError(error)}
        </p>
      ) : null}

      {invites.data && invites.data.length > 0 ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase text-slate-500">
            <tr>
              <th className="py-2">Email</th>
              <th>Role</th>
              <th>Expires</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {invites.data.map((i) => (
              <tr key={i.id} className="border-t">
                <td className="py-2">{i.email}</td>
                <td>{i.role}</td>
                <td>{day(i.expiresAt)}</td>
                <td className="text-right">
                  <button
                    type="button"
                    disabled={revoke.isPending}
                    onClick={() => {
                      if (window.confirm(`Revoke the invite for ${i.email}?`)) revoke.mutate(i.id);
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
      ) : (
        <p className="text-sm text-slate-500">No pending invites.</p>
      )}
    </section>
  );
}
