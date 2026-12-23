import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useSources, useRefreshSource, useDeleteSource } from '../../hooks/useSources';
import { SourceStatusBadge } from '../../components/sources/SourceStatusBadge';
import { Button } from '../../components/common/Button';
import { ErrorAlert } from '../../components/common/ErrorAlert';
import { LoadingSkeleton } from '../../components/common/LoadingSkeleton';
import { formatDate } from '../../lib/format';
import { filterSources } from './filterSources';

export function DataPage() {
  const navigate = useNavigate();
  const { data, isLoading, isError, refetch } = useSources();
  const refreshMutation = useRefreshSource();
  const deleteMutation = useDeleteSource();
  const [query, setQuery] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const visible = useMemo(() => filterSources(data ?? [], query), [data, query]);
  const loading = isLoading || (data === undefined && !isError);

  async function run(id: string, action: () => Promise<unknown>, fallback: string) {
    setActionError(null);
    setBusyId(id);
    try {
      await action();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : fallback);
    } finally {
      setBusyId(null);
      setConfirmId(null);
    }
  }

  return (
    <div className="min-h-screen bg-[#F8FAFD] text-[#1E293B] dark:bg-[#0F1117] dark:text-[#E2E8F0]">
      <header className="border-b border-[#E2E8F0] bg-white dark:border-[#272C36] dark:bg-[#161920]">
        <div className="mx-auto flex max-w-4xl items-center justify-between px-6 py-4">
          <Link to="/app" className="text-sm font-semibold text-[#1A73E8] hover:underline">
            ← Back to Bintu
          </Link>
          <span className="text-sm font-medium text-[#475569] dark:text-[#94A3B8]">Data</span>
        </div>
      </header>

      <main className="mx-auto max-w-4xl space-y-6 px-6 py-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold">Your sources</h1>
            <p className="mt-1 text-sm text-[#64748B] dark:text-[#94A3B8]">
              {data ? `${data.length} source${data.length === 1 ? '' : 's'} in your knowledge base.` : 'Loading sources…'}
            </p>
          </div>
          <input
            type="search"
            aria-label="Filter sources"
            placeholder="Filter by title or domain"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm sm:w-64 dark:border-[#2C3240] dark:bg-[#161920]"
          />
        </div>

        {actionError && <ErrorAlert message={actionError} onRetry={() => setActionError(null)} />}

        {isError && <ErrorAlert message="Sources failed to load." onRetry={() => refetch()} />}

        {loading && <LoadingSkeleton lines={6} />}

        {!loading && !isError && visible.length === 0 && (
          <p className="rounded-2xl border border-dashed border-[#CBD5E1] p-8 text-center text-sm text-[#64748B] dark:border-[#2C3240] dark:text-[#94A3B8]">
            {query.trim() ? 'No sources match this filter.' : 'No sources yet. Add one from the workspace.'}
          </p>
        )}

        <ul className="space-y-3">
          {visible.map((source) => {
            const busy = busyId === source.id;
            return (
              <li
                key={source.id}
                className="rounded-2xl border border-[#E2E8F0] bg-white p-4 dark:border-[#2C3240] dark:bg-[#161920]"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Link
                      to={`/sources/${encodeURIComponent(source.id)}`}
                      className="block truncate text-sm font-semibold text-[#1A73E8] hover:underline"
                    >
                      {source.title || source.url}
                    </Link>
                    <p className="mt-0.5 truncate text-xs text-[#64748B] dark:text-[#94A3B8]">
                      {source.domain} · Updated {formatDate(source.updatedDate)} · Chunks {source.chunkCount ?? '—'}
                    </p>
                  </div>
                  <SourceStatusBadge status={source.status} />
                </div>

                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={source.status !== 'Ready' || busy}
                    onClick={() => navigate(`/?sourceId=${encodeURIComponent(source.id)}`)}
                  >
                    Ask
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={busy}
                    onClick={() =>
                      void run(source.id, () => refreshMutation.mutateAsync({ sourceId: source.id }), 'Failed to refresh source.')
                    }
                  >
                    {busy && refreshMutation.isPending ? 'Refreshing…' : 'Refresh'}
                  </Button>
                  {confirmId === source.id ? (
                    <span className="flex items-center gap-2 text-xs text-[#475569] dark:text-[#94A3B8]">
                      Delete this source?
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void run(source.id, () => deleteMutation.mutateAsync(source.id), 'Failed to delete source.')}
                        className="rounded-md bg-red-600 px-2 py-1 font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                      >
                        Yes, delete
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmId(null)}
                        className="rounded-md px-2 py-1 font-medium hover:bg-black/5 dark:hover:bg-white/10"
                      >
                        Cancel
                      </button>
                    </span>
                  ) : (
                    <Button size="sm" variant="secondary" disabled={busy} onClick={() => setConfirmId(source.id)}>
                      Delete
                    </Button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      </main>
    </div>
  );
}
