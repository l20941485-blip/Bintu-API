import { useState } from 'react';
import { AdminNav } from './AdminNav';
import { describeAdminError, type StatusClass } from '../../api/admin';
import { useAdminRequests } from '../../hooks/useAdminRequests';

const when = (iso: string) => iso.replace('T', ' ').slice(0, 19);
const badge = (code: number | null) =>
  code === null
    ? 'bg-slate-100 text-slate-600'
    : code >= 500
      ? 'bg-red-100 text-red-700'
      : code >= 400
        ? 'bg-amber-100 text-amber-800'
        : 'bg-green-100 text-green-700';

export function RequestsPage() {
  const [orgId, setOrgId] = useState('');
  const [statusClass, setStatusClass] = useState<StatusClass | ''>('');
  const [endpoint, setEndpoint] = useState('');
  const [cursors, setCursors] = useState<string[]>([]);
  const org = orgId.trim() || null;
  const before = cursors.length > 0 ? cursors[cursors.length - 1] : null;
  const requests = useAdminRequests({
    organizationId: org,
    statusClass: statusClass || null,
    endpoint: endpoint.trim() || null,
    before,
  });
  const rows = requests.data?.rows ?? [];
  const nextBefore = requests.data?.nextBefore ?? null;
  const resetPaging = () => setCursors([]);

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <AdminNav />
      <h1 className="text-xl font-semibold">Requests</h1>

      <div className="flex flex-wrap items-end gap-3">
        <label className="min-w-[14rem] flex-1 text-xs">
          Organization ID (leave empty for personal requests)
          <input
            className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={orgId}
            onChange={(e) => {
              setOrgId(e.target.value);
              resetPaging();
            }}
          />
        </label>
        <label className="text-xs">
          Status
          <select
            className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={statusClass}
            onChange={(e) => {
              setStatusClass(e.target.value as StatusClass | '');
              resetPaging();
            }}
          >
            <option value="">All</option>
            <option value="2xx">2xx</option>
            <option value="4xx">4xx</option>
            <option value="5xx">5xx</option>
          </select>
        </label>
        <label className="text-xs">
          Endpoint (exact match)
          <input
            className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={endpoint}
            onChange={(e) => {
              setEndpoint(e.target.value);
              resetPaging();
            }}
            placeholder="/api/v1/..."
          />
        </label>
      </div>

      {requests.error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {describeAdminError(requests.error)}
        </p>
      ) : null}
      {requests.isLoading ? <p className="text-sm text-slate-500">Loading requests…</p> : null}
      {requests.data && rows.length === 0 ? (
        <p className="text-sm text-slate-500">No requests match these filters.</p>
      ) : null}

      {rows.length > 0 ? (
        <>
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2">Time (UTC)</th>
                <th>Method</th>
                <th>Endpoint</th>
                <th>Status</th>
                <th className="text-right">Latency</th>
                <th>Feature</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-t">
                  <td className="py-2 whitespace-nowrap">{when(r.occurredAt)}</td>
                  <td>{r.method || '—'}</td>
                  <td className="break-all font-mono text-xs">{r.endpoint || '—'}</td>
                  <td>
                    <span className={`rounded px-2 py-0.5 text-xs ${badge(r.statusCode)}`}>
                      {r.statusCode ?? '—'}
                    </span>
                  </td>
                  <td className="text-right">{r.latencyMs === null ? '—' : `${r.latencyMs} ms`}</td>
                  <td>
                    {r.feature ?? '—'}
                    {r.cacheHit ? ' (cached)' : ''}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={cursors.length === 0}
              onClick={() => setCursors((c) => c.slice(0, -1))}
              className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-50"
            >
              Newer
            </button>
            <button
              type="button"
              disabled={!nextBefore}
              onClick={() => nextBefore && setCursors((c) => [...c, nextBefore])}
              className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-50"
            >
              Older
            </button>
          </div>
        </>
      ) : null}
    </main>
  );
}
