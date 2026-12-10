import { useState } from 'react';
import type { Source } from '../types/source';
import { SourceStatusBadge } from '../components/sources/SourceStatusBadge';
import { Button } from '../components/common/Button';
import { ConfirmDialog } from '../components/common/ConfirmDialog';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { useToast } from '../components/common/Toast';
import { useDeleteSource, useRefreshSource, useSourceChunks } from '../hooks/useSources';
import { formatDate } from '../lib/format';

interface SourceDetailPanelProps {
  source: Source | null;
  onAsk?: (source: Source) => void;
  onDeleted?: (sourceId: string) => void;
}

export function SourceDetailPanel({ source, onAsk, onDeleted }: SourceDetailPanelProps) {
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const { data: chunks, isLoading: chunksLoading } = useSourceChunks(source?.id ?? '');
  const deleteMutation = useDeleteSource();
  const refreshMutation = useRefreshSource();
  const { showToast } = useToast();

  if (!source) {
    return (
      <div className="flex items-center justify-center h-full p-4">
        <EmptyState
          icon="📋"
          title="No source selected"
          description="Select a source from the library to view its details and chunks."
        />
      </div>
    );
  }

  const displayedChunkCount = chunks ? chunks.length : (source.chunkCount ?? 0);

  const handleRefresh = () => {
    refreshMutation.mutate(source.id, {
      onSuccess: () => {
        showToast('Source refreshed.', 'success');
      },
      onError: (err) => {
        const message =
          err instanceof Error && err.message
            ? err.message
            : 'Failed to refresh source.';
        showToast(message, 'error');
      },
    });
  };

  const handleDelete = () => {
    deleteMutation.mutate(source.id, {
      onSuccess: () => {
        showToast('Source deleted.', 'success');
        setShowDeleteConfirm(false);
        onDeleted?.(source.id);
      },
      onError: (err) => {
        const message =
          err instanceof Error && err.message
            ? err.message
            : 'Failed to delete source.';
        showToast(message, 'error');
      },
    });
  };

  const telemetryRows: Array<{ label: string; value: string }> = [];
  if (source.finalUrl && source.finalUrl !== source.url) {
    telemetryRows.push({ label: 'Final URL', value: source.finalUrl });
  }
  if (typeof source.approxTokens === 'number') {
    telemetryRows.push({ label: 'Approx tokens', value: String(source.approxTokens) });
  }
  if (typeof source.htmlTokens === 'number') {
    telemetryRows.push({ label: 'HTML tokens', value: String(source.htmlTokens) });
  }
  if (typeof source.tokensSavedEstimate === 'number') {
    telemetryRows.push({
      label: 'Tokens saved',
      value: String(source.tokensSavedEstimate),
    });
  }
  if (source.cacheLayer) {
    const cacheText =
      typeof source.cacheHit === 'boolean'
        ? `${source.cacheLayer} (${source.cacheHit ? 'hit' : 'miss'})`
        : source.cacheLayer;
    telemetryRows.push({
      label: 'Cache',
      value: source.revalidated ? `${cacheText}, revalidated` : cacheText,
    });
  } else if (source.revalidated) {
    telemetryRows.push({ label: 'Cache', value: 'revalidated' });
  }
  if (source.limitingFactor && source.limitingFactor !== 'none') {
    telemetryRows.push({
      label: 'Limit factor',
      value: source.truncated ? `${source.limitingFactor} (truncated)` : source.limitingFactor,
    });
  } else if (source.truncated) {
    telemetryRows.push({ label: 'Truncated', value: 'yes' });
  }

  return (
    <div className="p-4 space-y-5">
      <div className="border-b border-slate-200 pb-4">
        <h2 className="text-base font-semibold text-slate-800 leading-snug mb-1">{source.title}</h2>
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-xs text-primary-600 hover:underline break-all"
        >
          {source.url}
        </a>

        <div className="flex items-center gap-2 mt-3 flex-wrap">
          {onAsk && (
            <Button
              size="sm"
              variant="primary"
              disabled={source.status !== 'Ready'}
              onClick={() => onAsk(source)}
            >
              Ask
            </Button>
          )}
          <Button
            size="sm"
            variant="secondary"
            disabled={source.status === 'Processing'}
            isLoading={refreshMutation.isPending}
            onClick={handleRefresh}
          >
            Refresh
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="text-red-600 hover:bg-red-50"
            onClick={() => setShowDeleteConfirm(true)}
          >
            Delete
          </Button>
        </div>
      </div>

      <div className="space-y-2.5 border-b border-slate-200 pb-4">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-24">Status</span>
          <SourceStatusBadge status={source.status} />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-24">Domain</span>
          <span className="text-xs text-slate-700">{source.domain}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-24">Added</span>
          <span className="text-xs text-slate-700">{formatDate(source.addedDate)}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-24">Doc ID</span>
          <span className="text-xs text-slate-700 font-mono break-all">
            {source.documentId || '—'}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-24">Chunks</span>
          <span className="text-xs text-slate-700">{displayedChunkCount}</span>
        </div>
        {telemetryRows.map((row) => (
          <div key={row.label} className="flex items-start gap-2">
            <span className="text-xs font-medium text-slate-500 w-24 flex-shrink-0">
              {row.label}
            </span>
            <span className="text-xs text-slate-700 font-mono break-all">{row.value}</span>
          </div>
        ))}
      </div>

      {source.summary && (
        <div className="border-b border-slate-200 pb-4">
          <h3 className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1.5">
            Summary
          </h3>
          <p className="text-sm text-slate-700 leading-relaxed">{source.summary}</p>
        </div>
      )}

      {chunksLoading && <LoadingSkeleton lines={4} />}

      {chunks && chunks.length > 0 && (
        <div>
          <h3 className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-2">
            Chunk Preview ({chunks.length})
          </h3>
          <div className="space-y-2">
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
                  className="p-3 border border-slate-200 rounded-lg bg-slate-50"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-semibold text-slate-700">
                      Chunk {chunk.index}
                    </span>
                    <span className="text-xs text-slate-400">
                      {chunk.tokenCount} tokens
                      {hasSpan ? ` · ${chunk.charStart}–${chunk.charEnd}` : ''}
                    </span>
                  </div>
                  {chunk.headingPath && (
                    <p className="text-xs text-slate-500 mb-1">{chunk.headingPath}</p>
                  )}
                  {flags.length > 0 && (
                    <p className="text-[11px] font-mono text-slate-500 mb-1.5">
                      {flags.join(' · ')}
                    </p>
                  )}
                  <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-wrap break-words">
                    {chunk.excerpt.replace(/^\s+/, '')}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <ConfirmDialog
        isOpen={showDeleteConfirm}
        title="Delete source"
        message={`Are you sure you want to delete "${source.title}"? This action cannot be undone.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setShowDeleteConfirm(false)}
      />
    </div>
  );
}
