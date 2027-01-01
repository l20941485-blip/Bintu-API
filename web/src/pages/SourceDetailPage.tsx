import { useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import {
  useSourceDetail,
  useSourceChunks,
  useRefreshSource,
  useDeleteSource,
} from '../hooks/useSources';
import { SourceStatusBadge } from '../components/sources/SourceStatusBadge';
import { Button } from '../components/common/Button';
import { ErrorAlert } from '../components/common/ErrorAlert';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { formatDate } from '../lib/format';

export function SourceDetailPage() {
  const { sourceId } = useParams<{ sourceId: string }>();
  const navigate = useNavigate();
  const activeId = sourceId || '';

  const backToWorkspace = (e: { preventDefault(): void; metaKey?: boolean; ctrlKey?: boolean; shiftKey?: boolean }) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    const idx = (window.history.state as { idx?: number } | null)?.idx ?? 0;
    if (idx > 0) navigate(-1);
    else navigate(`/?sourceId=${encodeURIComponent(activeId)}`);
  };

  const { data: source, isLoading, isError, refetch } = useSourceDetail(activeId);
  const { data: chunks } = useSourceChunks(activeId);
  const refreshMutation = useRefreshSource();
  const deleteMutation = useDeleteSource();
  const [actionError, setActionError] = useState<string | null>(null);
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  if (isLoading) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-8">
        <LoadingSkeleton lines={8} />
      </div>
    );
  }

  if (isError || !source) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-8">
        <ErrorAlert
          message="Source not found or failed to load."
          onRetry={() => refetch()}
        />
        <Link
          to=\"/app\"
          onClick={backToWorkspace}
          className="inline-block mt-4 text-sm text-primary-600 dark:text-[#8AB4F8] hover:underline"
        >
          ← Back to workspace
        </Link>
      </div>
    );
  }

  const handleAskAboutSource = () => {
    navigate(`/?sourceId=${encodeURIComponent(source.id)}`);
  };

  const handleRefresh = async () => {
    if (!source.id) return;
    setActionError(null);
    try {
      await refreshMutation.mutateAsync({ sourceId: source.id });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to refresh source.');
    }
  };

  const handleDelete = async () => {
    if (!source.id) return;
    setActionError(null);
    try {
      await deleteMutation.mutateAsync(source.id);
      navigate('/app', { replace: true });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to delete source.');
    }
  };

  const isBusy = refreshMutation.isPending || deleteMutation.isPending;

  const metadataItems: Array<{ label: string; value: string; mono?: boolean }> = [
    { label: 'Document ID', value: source.documentId || '—', mono: true },
    { label: 'Added Date', value: formatDate(source.addedDate) },
    { label: 'Last Updated', value: formatDate(source.updatedDate) },
    { label: 'Chunk Count', value: String(source.chunkCount ?? chunks?.length ?? '—') },
    { label: 'Domain', value: source.domain },
  ];

  if (source.finalUrl && source.finalUrl !== source.url) {
    metadataItems.push({ label: 'Final URL', value: source.finalUrl, mono: true });
  }

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <Link
        to=\"/app\"
          onClick={backToWorkspace}
        className="inline-block mb-6 text-sm text-primary-600 dark:text-[#8AB4F8] hover:underline"
      >
        ← Back to workspace
      </Link>

      <div className="space-y-6">
        <div>
          <div className="flex items-start justify-between gap-4 mb-2">
            <h1 className="text-2xl font-bold text-slate-800 dark:text-[#E2E8F0]">{source.title}</h1>
            <SourceStatusBadge status={source.status} />
          </div>
          <a
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-primary-600 dark:text-[#8AB4F8] hover:underline break-all"
          >
            {source.url}
          </a>
        </div>

        {actionError && (
          <ErrorAlert message={actionError} onRetry={() => setActionError(null)} />
        )}

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-4 border border-slate-200 rounded-lg bg-slate-50 dark:border-[#2C3240] dark:bg-[#161920]">
          {metadataItems.map((item) => (
            <div key={item.label} className="min-w-0">
              <dt className="text-xs font-medium text-slate-500 dark:text-[#94A3B8]">{item.label}</dt>
              <dd
                className={`text-sm text-slate-700 dark:text-[#E2E8F0] mt-0.5 break-all ${
                  item.mono ? 'font-mono' : ''
                }`}
              >
                {item.value}
              </dd>
            </div>
          ))}
        </dl>

        <div className="flex items-center gap-3">
          <Button
            variant="primary"
            disabled={source.status !== 'Ready' || isBusy}
            onClick={handleAskAboutSource}
          >
            Ask about this source
          </Button>
          <Button
            variant="secondary"
            disabled={source.status === 'Processing' || isBusy}
            onClick={handleRefresh}
          >
            {refreshMutation.isPending ? 'Refreshing…' : 'Refresh'}
          </Button>
          {confirmingDelete ? (
            <span className="flex items-center gap-2 text-sm text-slate-600 dark:text-[#94A3B8]">
              Delete this source?
              <Button variant="danger" size="sm" disabled={isBusy} onClick={handleDelete}>
                {deleteMutation.isPending ? 'Deleting…' : 'Yes, delete'}
              </Button>
              <Button variant="ghost" size="sm" disabled={isBusy} onClick={() => setConfirmingDelete(false)}>
                Cancel
              </Button>
            </span>
          ) : (
            <Button
              variant="ghost"
              className="text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
              disabled={isBusy}
              onClick={() => setConfirmingDelete(true)}
            >
              Delete
            </Button>
          )}
        </div>

        {chunks && chunks.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-slate-700 dark:text-[#E2E8F0] mb-3">
              Chunk Preview ({chunks.length} chunks)
            </h2>
            <div className="space-y-3">
              {chunks.map((chunk) => {
                return (
                  <div
                    key={chunk.index}
                    className="p-4 border border-slate-200 rounded-lg bg-white dark:border-[#2C3240] dark:bg-[#161920]"
                  >
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="text-sm font-semibold text-slate-700 dark:text-[#E2E8F0]">
                        Chunk {chunk.index}
                      </span>
                    </div>
                    {chunk.headingPath && (
                      <p className="text-xs text-slate-500 dark:text-[#94A3B8] mb-1.5 font-medium">
                        {chunk.headingPath}
                      </p>
                    )}
                    <p className="text-sm text-slate-700 dark:text-[#CBD5E1] leading-relaxed whitespace-pre-wrap break-words">
                      {chunk.excerpt}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
