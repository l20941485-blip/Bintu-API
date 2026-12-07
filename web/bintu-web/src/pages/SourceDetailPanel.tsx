import type { Source } from '../types/source';
import { SourceStatusBadge } from '../components/sources/SourceStatusBadge';
import { Button } from '../components/common/Button';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { useSourceChunks } from '../hooks/useSources';
import { formatDate } from '../lib/format';

interface SourceDetailPanelProps {
  source: Source | null;
}

export function SourceDetailPanel({ source }: SourceDetailPanelProps) {
  const { data: chunks, isLoading: chunksLoading } = useSourceChunks(
    source?.id ?? ''
  );

  if (!source) {
    return (
      <div className="flex items-center justify-center h-full">
        <EmptyState
          icon="📋"
          title="No source selected"
          description="Select a source from the library to view its details."
        />
      </div>
    );
  }

  return (
    <div className="p-4 space-y-4">
      <div>
        <h2 className="text-base font-semibold text-slate-800 mb-1">{source.title}</h2>
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-xs text-primary-600 hover:underline break-all"
        >
          {source.url}
        </a>
      </div>

      <div className="space-y-3">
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
          <span className="text-xs text-slate-700 font-mono">
            {source.documentId || '—'}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 w-20">Chunks</span>
          <span className="text-xs text-slate-700">{source.chunkCount}</span>
        </div>
      </div>

      {source.summary && (
        <div>
          <h3 className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-1">
            Summary
          </h3>
          <p className="text-sm text-slate-700 leading-relaxed">{source.summary}</p>
        </div>
      )}

      <div className="flex items-center gap-2">
        <Button size="sm" variant="primary" disabled={source.status !== 'Ready'}>
          Ask
        </Button>
        <Button size="sm" variant="secondary" disabled={source.status === 'Processing'}>
          Refresh
        </Button>
        <Button size="sm" variant="ghost" className="text-red-600 hover:bg-red-50">
          Delete
        </Button>
      </div>

      {chunks && chunks.length > 0 && (
        <div>
          <h3 className="text-xs font-semibold text-slate-600 uppercase tracking-wide mb-2">
            Chunk Preview
          </h3>
          <div className="space-y-2">
            {chunks.map((chunk) => (
              <div
                key={chunk.index}
                className="p-3 border border-slate-200 rounded-lg bg-slate-50"
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs font-semibold text-slate-600">
                    Chunk {chunk.index}
                  </span>
                  <span className="text-xs text-slate-400">
                    {chunk.tokenCount} tokens
                  </span>
                </div>
                <p className="text-xs text-slate-500 mb-1">{chunk.headingPath}</p>
                <p className="text-xs text-slate-700 leading-relaxed">{chunk.excerpt}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {chunksLoading && <LoadingSkeleton lines={4} />}
    </div>
  );
}
