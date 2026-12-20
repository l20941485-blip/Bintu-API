import { useState } from 'react';
import { AdminNav } from './AdminNav';
import { OrgSelect } from './OrgSelect';
import { NewOrganizationForm } from './NewOrganizationForm';
import { InvitesPanel } from './InvitesPanel';
import { describeAdminError, MEMBER_ROLES, type MemberRole } from '../../api/admin';
import {
  useAdminMembers,
  useChangeMemberRole,
  useRemoveAdminMember,
} from '../../hooks/useAdminMembers';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const day = (iso: string | null) => (iso ? iso.slice(0, 10) : '—');

export function MembersPage() {
  const [orgId, setOrgId] = useState('');
  const trimmed = orgId.trim();
  const org = UUID.test(trimmed) ? trimmed : null;
  const members = useAdminMembers(org);
  const changeRole = useChangeMemberRole(org);
  const remove = useRemoveAdminMember(org);
  const error = members.error ?? changeRole.error ?? remove.error;
  const busy = changeRole.isPending || remove.isPending;

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <AdminNav />
      <h1 className="text-xl font-semibold">Members</h1>

      <OrgSelect
        value={orgId}
        onChange={setOrgId}
        label="Organization"
        personalLabel="Select an organization"
      />

      <NewOrganizationForm onCreated={setOrgId} />

      {!org ? (
        <p className="text-sm text-slate-500">
          {trimmed ? 'Enter a valid organization ID.' : 'Enter an organization ID to see its members.'}
        </p>
      ) : null}

      {error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {describeAdminError(error)}
        </p>
      ) : null}
      {org ? <InvitesPanel organizationId={org} /> : null}
      {members.isLoading ? <p className="text-sm text-slate-500">Loading members…</p> : null}
      {members.data && members.data.length === 0 ? (
        <p className="text-sm text-slate-500">No members found.</p>
      ) : null}

      {members.data && members.data.length > 0 ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase text-slate-500">
            <tr>
              <th className="py-2">User ID</th>
              <th>Role</th>
              <th>Joined</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {members.data.map((m) => (
              <tr key={m.userId} className="border-t">
                <td className="py-2 font-mono text-xs">{m.userId}</td>
                <td>
                  <select
                    aria-label={`Role for ${m.userId}`}
                    className="rounded-lg border px-2 py-1 text-sm dark:bg-slate-900"
                    value={m.role}
                    disabled={busy}
                    onChange={(e) => {
                      const role = e.target.value as MemberRole;
                      if (
                        m.role === 'owner' &&
                        !window.confirm('Change this owner to a lower role?')
                      ) {
                        return;
                      }
                      changeRole.mutate({ userId: m.userId, role });
                    }}
                  >
                    {MEMBER_ROLES.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </td>
                <td>{day(m.createdAt)}</td>
                <td className="text-right">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      if (
                        window.confirm(
                          `Remove ${m.userId}? Their API keys in this organization will be revoked.`
                        )
                      ) {
                        remove.mutate(m.userId);
                      }
                    }}
                    className="text-red-600 hover:underline disabled:opacity-50"
                  >
                    Remove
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
