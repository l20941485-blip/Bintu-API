import { useState } from 'react';
import { AdminNav } from './AdminNav';
import { describeAdminError } from '../../api/admin';
import { useAdminPlan } from '../../hooks/useAdminPlan';

const nf = new Intl.NumberFormat();
const day = (iso: string | null) => (iso ? iso.slice(0, 10) : '—');

function formatAmount(feature: string, value: number): string {
  if (feature !== 'storage_bytes') return nf.format(value);
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  let size = value;
  let i = 0;
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024;
    i += 1;
  }
  return `${i === 0 ? size : size.toFixed(1)} ${units[i]}`;
}

export function PlanPage() {
  const [orgId, setOrgId] = useState('');
  const org = orgId.trim() || null;
  const plan = useAdminPlan(org);
  const data = plan.data;

  return (
    <main className="mx-auto max-w-4xl space-y-6 p-6 text-slate-900 dark:text-slate-100">
      <AdminNav />
      <h1 className="text-xl font-semibold">Plan</h1>

      <label className="block text-xs">
        Organization ID (leave empty for your personal plan)
        <input
          className="mt-1 w-full rounded-lg border px-3 py-2 text-sm dark:bg-slate-900"
          value={orgId}
          onChange={(e) => setOrgId(e.target.value)}
        />
      </label>

      {plan.error ? (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {describeAdminError(plan.error)}
        </p>
      ) : null}
      {plan.isLoading ? <p className="text-sm text-slate-500">Loading plan…</p> : null}

      {data ? (
        <>
          <div className="rounded-lg border p-4">
            <p className="text-xs uppercase text-slate-500">Current plan</p>
            <p className="text-2xl font-semibold capitalize">{data.plan}</p>
            <p className="mt-1 text-sm text-slate-500">
              {data.status} · {day(data.periodStart)} to {day(data.periodEnd)}
              {data.isFallback ? ' · no active subscription, free plan applies' : ''}
            </p>
          </div>

          {data.features.length === 0 ? (
            <p className="text-sm text-slate-500">No usage limits on this plan.</p>
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2">Feature</th>
                  <th className="text-right">Used</th>
                  <th className="text-right">Limit</th>
                  <th className="text-right">Remaining</th>
                  <th className="w-32" />
                </tr>
              </thead>
              <tbody>
                {data.features.map((f) => {
                  const pct = f.limit ? Math.min(100, Math.round((f.used / f.limit) * 100)) : 0;
                  return (
                    <tr key={f.feature} className="border-t">
                      <td className="py-2 font-medium">{f.feature}</td>
                      <td className="text-right">{formatAmount(f.feature, f.used)}</td>
                      <td className="text-right">
                        {f.limit === null ? 'Unlimited' : formatAmount(f.feature, f.limit)}
                      </td>
                      <td className="text-right">
                        {f.remaining === null ? '—' : formatAmount(f.feature, f.remaining)}
                      </td>
                      <td className="pl-3">
                        {f.limit ? (
                          <div className="h-2 rounded bg-slate-200">
                            <div
                              className={`h-2 rounded ${pct >= 90 ? 'bg-red-500' : 'bg-slate-900'}`}
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </>
      ) : null}
    </main>
  );
}
