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
      onError: () => {
        showToast('Failed to refresh source.', 'error');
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
      onError: () => {
        showToast('Failed to delete source.', 'error');
      },
    });
  };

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
          <span className="text-xs font-medium text-slate-500 w-20">Status</span>
          <SourceStatusBadge status={source.status} />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-20">Domain</span>
          <span className="text-xs text-slate-700">{source.domain}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-20">Added</span>
          <span className="text-xs text-slate-700">{formatDate(source.addedDate)}</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-20">Doc ID</span>
          <span className="text-xs text-slate-700 font-mono break-all">
            {source.documentId || '—'}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-20">Chunks</span>
          <span className="text-xs text-slate-700">{displayedChunkCount}</span>
        </div>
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
            {chunks.map((chunk) => (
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
                  </span>
                </div>
                {chunk.headingPath && (
                  <p className="text-xs text-slate-500 mb-1.5">{chunk.headingPath}</p>
                )}
                <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-wrap break-words">
                  {chunk.excerpt.replace(/^\s+/, '')}
                </p>
              </div>
            ))}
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
