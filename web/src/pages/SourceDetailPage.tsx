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

  const { data: source, isLoading, isError, refetch } = useSourceDetail(activeId);
  const { data: chunks } = useSourceChunks(activeId);
  const refreshMutation = useRefreshSource();
  const deleteMutation = useDeleteSource();
  const [actionError, setActionError] = useState<string | null>(null);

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
          to="/"
          className="inline-block mt-4 text-sm text-primary-600 hover:underline"
        >
          ← Back to research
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
      navigate('/', { replace: true });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Failed to delete source.');
    }
  };

  const isBusy = refreshMutation.isPending || deleteMutation.isPending;

  const metadataItems: Array<{ label: string; value: string; mono?: boolean }> = [
    { label: 'Document ID', value: source.documentId || '—', mono: true },
    { label: 'Added Date', value: formatDate(source.addedDate) },
    { label: 'Chunk Count', value: String(chunks ? chunks.length : source.chunkCount) },
    { label: 'Domain', value: source.domain },
  ];

  if (source.finalUrl && source.finalUrl !== source.url) {
    metadataItems.push({ label: 'Final URL', value: source.finalUrl, mono: true });
  }
  if (typeof source.approxTokens === 'number') {
    metadataItems.push({ label: 'Approx Tokens', value: String(source.approxTokens), mono: true });
  }
  if (typeof source.htmlTokens === 'number') {
    metadataItems.push({ label: 'HTML Tokens', value: String(source.htmlTokens), mono: true });
  }
  if (typeof source.tokensSavedEstimate === 'number') {
    metadataItems.push({
      label: 'Tokens Saved',
      value: String(source.tokensSavedEstimate),
      mono: true,
    });
  }
  if (source.cacheLayer) {
    const cacheStatus =
      typeof source.cacheHit === 'boolean'
        ? `${source.cacheLayer} (${source.cacheHit ? 'hit' : 'miss'})`
        : source.cacheLayer;
    metadataItems.push({ label: 'Cache', value: cacheStatus, mono: true });
  }
  if (source.limitingFactor && source.limitingFactor !== 'none') {
    metadataItems.push({
      label: 'Limit Factor',
      value: source.truncated ? `${source.limitingFactor} (truncated)` : source.limitingFactor,
      mono: true,
    });
  } else if (source.truncated) {
    metadataItems.push({ label: 'Truncated', value: 'yes', mono: true });
  }

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <Link
        to="/"
        className="inline-block mb-6 text-sm text-primary-600 hover:underline"
      >
        ← Back to research
      </Link>

      <div className="space-y-6">
        <div>
          <div className="flex items-start justify-between gap-4 mb-2">
            <h1 className="text-2xl font-bold text-slate-800">{source.title}</h1>
            <SourceStatusBadge status={source.status} />
          </div>
          <a
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-primary-600 hover:underline break-all"
          >
            {source.url}
          </a>
        </div>

        {actionError && (
          <ErrorAlert message={actionError} onRetry={() => setActionError(null)} />
        )}

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-4 border border-slate-200 rounded-lg bg-slate-50">
          {metadataItems.map((item) => (
            <div key={item.label} className="min-w-0">
              <dt className="text-xs font-medium text-slate-500">{item.label}</dt>
              <dd
                className={`text-sm text-slate-700 mt-0.5 break-all ${
                  item.mono ? 'font-mono' : ''
                }`}
              >
                {item.value}
              </dd>
            </div>
          ))}
        </dl>

        {source.summary && (
          <div>
            <h2 className="text-sm font-semibold text-slate-700 mb-1">Summary</h2>
            <p className="text-sm text-slate-600 leading-relaxed">{source.summary}</p>
          </div>
        )}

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
          <Button
            variant="ghost"
            className="text-red-600 hover:bg-red-50"
            disabled={isBusy}
            onClick={handleDelete}
          >
            {deleteMutation.isPending ? 'Deleting…' : 'Delete'}
          </Button>
        </div>

        {chunks && chunks.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-slate-700 mb-3">
              Chunk Preview ({chunks.length} chunks)
            </h2>
            <div className="space-y-3">
              {chunks.map((chunk) => {
                const hasSpan =
                  typeof chunk.charStart === 'number' && typeof chunk.charEnd === 'number';
                const flags: string[] = [];
                if (chunk.containsCode) flags.push('code');
                if (chunk.containsTable) flags.push('table');
                if (chunk.containsLinks) {
                  flags.push(
                    typeof chunk.linkCount === 'number'
                      ? `links (${chunk.linkCount})`
                      : 'links'
                  );
                }

                return (
                  <div
                    key={chunk.index}
                    className="p-4 border border-slate-200 rounded-lg bg-white"
                  >
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="text-sm font-semibold text-slate-700">
                        Chunk {chunk.index}
                      </span>
                      <span className="text-xs text-slate-400 bg-slate-100 px-2 py-0.5 rounded font-mono">
                        {chunk.tokenCount} tokens
                        {hasSpan ? ` · ${chunk.charStart}–${chunk.charEnd}` : ''}
                      </span>
                    </div>
                    {chunk.headingPath && (
                      <p className="text-xs text-slate-500 mb-1.5 font-medium">
                        {chunk.headingPath}
                      </p>
                    )}
                    {flags.length > 0 && (
                      <p className="text-xs font-mono text-slate-500 mb-2">
                        {flags.join(' · ')}
                      </p>
                    )}
                    <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-wrap break-words">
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
