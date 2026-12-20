import { useMemo, useState } from 'react';
import { AdminNav } from './AdminNav';
import { describeAdminError, totalsByFeature } from '../../api/admin';
import { useAdminUsage } from '../../hooks/useAdminUsage';

const RANGES = [7, 30, 90] as const;
const nf = new Intl.NumberFormat();

export function UsagePage() {
  const [days, setDays] = useState<number>(30);
  const [orgId, setOrgId] = useState('');
  const org = orgId.trim() || null;
  const usage = useAdminUsage(days, org);
  const rows = usage.data?.rows ?? [];
  const features = useMemo(() => totalsByFeature(rows), [rows]);
  const totalQuantity = rows.reduce((sum, r) => sum + r.quantity, 0);
  const totalEvents = rows.reduce((sum, r) => sum + r.events, 0);

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <AdminNav />
      <h1 className="text-xl font-semibold">Usage</h1>

      <div className="flex flex-wrap items-end gap-3">
        <label className="text-xs">
          Range
          <select
            className="mt-1 block rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
          >
            {RANGES.map((d) => (
              <option key={d} value={d}>
                Last {d} days
              </option>
            ))}
          </select>
        </label>
        <label className="min-w-[16rem] flex-1 text-xs">
          Organization ID (leave empty for personal usage)
          <input
            className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
            value={orgId}
            onChange={(e) => setOrgId(e.target.value)}
          />
        </label>
      </div>

      {usage.error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {describeAdminError(usage.error)}
        </p>
      ) : null}

      {usage.isLoading ? <p className="text-sm text-slate-500">Loading usage…</p> : null}
      {usage.data && rows.length === 0 ? (
        <p className="text-sm text-slate-500">No usage in this period.</p>
      ) : null}

      {rows.length > 0 ? (
        <>
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-lg border p-4">
              <p className="text-xs uppercase text-slate-500">Total quantity</p>
              <p className="text-2xl font-semibold">{nf.format(totalQuantity)}</p>
            </div>
            <div className="rounded-lg border p-4">
              <p className="text-xs uppercase text-slate-500">Events</p>
              <p className="text-2xl font-semibold">{nf.format(totalEvents)}</p>
            </div>
          </div>

          <section>
            <h2 className="mb-2 text-sm font-semibold">By feature</h2>
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2">Feature</th>
                  <th className="text-right">Quantity</th>
                  <th className="text-right">Events</th>
                </tr>
              </thead>
              <tbody>
                {features.map((f) => (
                  <tr key={f.feature} className="border-t">
                    <td className="py-2 font-medium">{f.feature}</td>
                    <td className="text-right">{nf.format(f.quantity)}</td>
                    <td className="text-right">{nf.format(f.events)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section>
            <h2 className="mb-2 text-sm font-semibold">Daily</h2>
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2">Day</th>
                  <th>Source</th>
                  <th>Feature</th>
                  <th className="text-right">Quantity</th>
                  <th className="text-right">Events</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={`${r.day}|${r.source}|${r.feature}`} className="border-t">
                    <td className="py-2">{r.day}</td>
                    <td>{r.source}</td>
                    <td>{r.feature}</td>
                    <td className="text-right">{nf.format(r.quantity)}</td>
                    <td className="text-right">{nf.format(r.events)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      ) : null}
    </main>
  );
}
