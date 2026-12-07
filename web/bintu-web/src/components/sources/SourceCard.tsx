import { useState } from 'react';
import type { Source } from '../../types/source';
import { SourceStatusBadge } from './SourceStatusBadge';
import { Button } from '../common/Button';
import { ConfirmDialog } from '../common/ConfirmDialog';
import { useToast } from '../common/Toast';
import { useDeleteSource, useRefreshSource } from '../../hooks/useSources';
import { formatDate, truncateUrl } from '../../lib/format';

interface SourceCardProps {
  source: Source;
  isSelected: boolean;
  onSelect: (source: Source) => void;
  onAsk: (source: Source) => void;
}

export function SourceCard({ source, isSelected, onSelect, onAsk }: SourceCardProps) {
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const deleteMutation = useDeleteSource();
  const refreshMutation = useRefreshSource();
  const { showToast } = useToast();

  const handleDelete = () => {
    deleteMutation.mutate(source.id, {
      onSuccess: () => {
        showToast('Source deleted.', 'success');
        setShowDeleteConfirm(false);
      },
    });
  };

  const handleRefresh = () => {
    refreshMutation.mutate(source.id, {
      onSuccess: () => {
        showToast('Source refreshed.', 'success');
      },
    });
  };

  return (
    <>
      <div
        className={`p-4 border rounded-lg cursor-pointer transition-colors ${
          isSelected
            ? 'border-primary-300 bg-primary-50'
            : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50'
        }`}
        onClick={() => onSelect(source)}
        role="button"
        tabIndex={0}
        aria-pressed={isSelected}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onSelect(source);
          }
        }}
      >
        <div className="flex items-start justify-between gap-2 mb-2">
          <h3 className="text-sm font-semibold text-slate-800 leading-tight line-clamp-2">
            {source.title}
          </h3>
          <SourceStatusBadge status={source.status} />
        </div>

        <p className="text-xs text-slate-500 mb-1 truncate" title={source.url}>
          {truncateUrl(source.url, 50)}
        </p>

        <div className="flex items-center gap-3 text-xs text-slate-400 mb-3">
          <span>{source.domain}</span>
          <span>•</span>
          <span>{formatDate(source.addedDate)}</span>
          {source.chunkCount > 0 && (
            <>
              <span>•</span>
              <span>{source.chunkCount} chunks</span>
            </>
          )}
        </div>

        {source.documentId && (
          <p className="text-xs text-slate-400 mb-3 font-mono truncate" title={source.documentId}>
            ID: {source.documentId.slice(0, 8)}…
          </p>
        )}

        <div className="flex items-center gap-2 flex-wrap" onClick={(e) => e.stopPropagation()}>
          <Button
            size="sm"
            variant="primary"
            onClick={() => onAsk(source)}
            disabled={source.status !== 'Ready'}
          >
            Ask
          </Button>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => onSelect(source)}
          >
            Inspect
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={handleRefresh}
            disabled={source.status === 'Processing'}
            isLoading={refreshMutation.isPending}
          >
            Refresh
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setShowDeleteConfirm(true)}
            className="text-red-600 hover:bg-red-50"
          >
            Delete
          </Button>
        </div>
      </div>

      <ConfirmDialog
        isOpen={showDeleteConfirm}
        title="Delete source"
        message={`Are you sure you want to delete "${source.title}"? This action cannot be undone.`}
        confirmLabel="Delete"
        variant="danger"
        onConfirm={handleDelete}
        onCancel={() => setShowDeleteConfirm(false)}
      />
    </>
  );
}
