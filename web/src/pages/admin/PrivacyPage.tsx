import { useState } from 'react';
import { Link } from 'react-router-dom';
import { AdminNav } from './AdminNav';
import { OrgSelect } from './OrgSelect';
import { describeAdminError } from '../../api/admin';
import { clearStoredAuthState } from '../../api/client';
import { supabase } from '../../lib/supabase';
import { useAdminOrganizations } from '../../hooks/useAdminOrganizations';
import { LEGAL } from '../legal/legalConfig';
import {
  useAcceptPolicies,
  useAuditEvents,
  useDeleteAccount,
  useDeleteOrganization,
  useExportMyData,
  useExportOrganization,
  usePolicyAcceptances,
} from '../../hooks/useAdminPrivacy';

const fmt = (iso: string) => iso.replace('T', ' ').slice(0, 19);

export function PrivacyPage() {
  const [orgId, setOrgId] = useState('');
  const [accountConfirm, setAccountConfirm] = useState('');
  const [orgConfirm, setOrgConfirm] = useState('');
  const orgs = useAdminOrganizations();
  const selected = (orgs.data ?? []).find((o) => o.id === orgId) ?? null;
  const isOwner = selected?.role === 'owner';
  const isManager = isOwner || selected?.role === 'admin';

  const exportMine = useExportMyData();
  const exportOrg = useExportOrganization();
  const deleteAccount = useDeleteAccount();
  const deleteOrg = useDeleteOrganization();
  const audit = useAuditEvents(selected?.id ?? null, Boolean(isManager));
  const acceptances = usePolicyAcceptances();
  const accept = useAcceptPolicies();
  const acceptedDocs = new Set(
    (acceptances.data ?? []).filter((a) => a.version === LEGAL.version).map((a) => a.document)
  );
  const accepted = acceptedDocs.has('terms') && acceptedDocs.has('privacy');

  const error =
    exportMine.error ?? exportOrg.error ?? deleteAccount.error ?? deleteOrg.error ?? audit.error ?? acceptances.error ?? accept.error;

  function onDeleteAccount(event: React.FormEvent) {
    event.preventDefault();
    deleteAccount.mutate(undefined, {
      onSuccess: async () => {
        clearStoredAuthState();
        try {
          await supabase.auth.signOut({ scope: 'local' });
        } catch {
          // the account is already gone; local sign-out is best effort
        }
        window.location.assign('/');
      },
    });
  }

  function onDeleteOrg(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    deleteOrg.mutate(
      { organizationId: selected.id, confirmName: orgConfirm.trim() },
      {
        onSuccess: () => {
          setOrgId('');
          setOrgConfirm('');
        },
      }
    );
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <AdminNav />
      <h1 className="text-xl font-semibold">Privacy</h1>

      {error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {describeAdminError(error)}
        </p>
      ) : null}

      <section className="space-y-2 rounded-lg border p-4">
        <h2 className="font-medium">Policies</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Current version {LEGAL.version}.{' '}
          {accepted ? 'You have accepted this version.' : 'You have not accepted this version yet.'}
        </p>
        <p className="text-sm">
          <Link className="underline" to="/privacy">Privacy policy</Link>
          {' - '}
          <Link className="underline" to="/terms">Terms</Link>
          {' - '}
          <Link className="underline" to="/subprocessors">Subprocessors</Link>
          {' - '}
          <Link className="underline" to="/security">Security</Link>
        </p>
        {!accepted ? (
          <button
            type="button"
            className="rounded-lg bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50"
            disabled={accept.isPending || acceptances.isLoading}
            onClick={() => accept.mutate()}
          >
            {accept.isPending ? 'Saving...' : 'Accept terms and privacy policy'}
          </button>
        ) : null}
      </section>

      <section className="space-y-2 rounded-lg border p-4">
        <h2 className="font-medium">Your data</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Download a JSON file with your profile, memberships, API key metadata (never key
          secrets), feedback, request and usage history, and documents.
        </p>
        <button
          type="button"
          className="rounded-lg bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50"
          disabled={exportMine.isPending}
          onClick={() => exportMine.mutate()}
        >
          {exportMine.isPending ? 'Preparing...' : 'Export my data'}
        </button>
      </section>

      <section className="space-y-3 rounded-lg border p-4">
        <h2 className="font-medium">Organization</h2>
        <OrgSelect value={orgId} onChange={setOrgId} label="Organization" personalLabel="Choose an organization" />
        {!selected ? (
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Select an organization to export its data or view its audit log.
          </p>
        ) : null}
        {selected && !isManager ? (
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Only owners and admins can export data or view the audit log.
          </p>
        ) : null}
        {selected && isManager ? (
          <>
            <button
              type="button"
              className="rounded-lg bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50"
              disabled={exportOrg.isPending}
              onClick={() => exportOrg.mutate(selected.id)}
            >
              {exportOrg.isPending ? 'Preparing...' : 'Export organization data'}
            </button>

            <h3 className="pt-2 text-sm font-medium">Audit log</h3>
            {audit.isLoading ? <p className="text-sm">Loading...</p> : null}
            {audit.data && audit.data.length === 0 ? (
              <p className="text-sm text-slate-600 dark:text-slate-300">No audit events yet.</p>
            ) : null}
            {audit.data && audit.data.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b">
                      <th className="py-1 pr-3">Time (UTC)</th>
                      <th className="py-1 pr-3">Actor</th>
                      <th className="py-1 pr-3">Action</th>
                      <th className="py-1 pr-3">Outcome</th>
                      <th className="py-1 pr-3">Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {audit.data.map((e, i) => (
                      <tr key={`${e.occurredAt}-${i}`} className="border-b align-top">
                        <td className="py-1 pr-3 whitespace-nowrap">{fmt(e.occurredAt)}</td>
                        <td className="py-1 pr-3 break-all">
                          {e.actorType}: {e.actor}
                        </td>
                        <td className="py-1 pr-3">{e.action}</td>
                        <td className="py-1 pr-3">{e.outcome}</td>
                        <td className="py-1 pr-3">{e.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </>
        ) : null}
      </section>

      {selected && isOwner ? (
        <section className="space-y-2 rounded-lg border border-red-300 p-4">
          <h2 className="font-medium text-red-700">Delete organization</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Permanently deletes this organization with its members, invites, collections,
            documents, usage and request logs, and subscription records. Audit events are kept
            in anonymized form. This cannot be undone.
          </p>
          <form onSubmit={onDeleteOrg} className="flex flex-wrap items-end gap-2">
            <label className="min-w-[14rem] flex-1 text-xs">
              Type <strong>{selected.name}</strong> to confirm
              <input
                className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
                value={orgConfirm}
                onChange={(e) => setOrgConfirm(e.target.value)}
                autoComplete="off"
              />
            </label>
            <button
              type="submit"
              className="rounded-lg bg-red-600 px-3 py-2 text-sm text-white disabled:opacity-50"
              disabled={deleteOrg.isPending || orgConfirm.trim() !== selected.name.trim()}
            >
              {deleteOrg.isPending ? 'Deleting...' : 'Delete organization'}
            </button>
          </form>
        </section>
      ) : null}

      <section className="space-y-2 rounded-lg border border-red-300 p-4">
        <h2 className="font-medium text-red-700">Delete my account</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300">
          Permanently deletes your login, API keys, feedback, request and usage history, and
          personal documents. It is blocked while you are the only owner of an organization:
          transfer ownership or delete that organization first. Audit events about you are kept
          in anonymized form.
        </p>
        <form onSubmit={onDeleteAccount} className="flex flex-wrap items-end gap-2">
          <label className="min-w-[14rem] flex-1 text-xs">
            Type <strong>DELETE</strong> to confirm
            <input
              className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
              value={accountConfirm}
              onChange={(e) => setAccountConfirm(e.target.value)}
              autoComplete="off"
            />
          </label>
          <button
            type="submit"
            className="rounded-lg bg-red-600 px-3 py-2 text-sm text-white disabled:opacity-50"
            disabled={deleteAccount.isPending || accountConfirm !== 'DELETE'}
          >
            {deleteAccount.isPending ? 'Deleting...' : 'Delete my account'}
          </button>
        </form>
      </section>
    </main>
  );
}
