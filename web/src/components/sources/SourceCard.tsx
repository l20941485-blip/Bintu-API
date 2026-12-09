import type { Source } from '../../types/source';
import { SourceStatusBadge } from './SourceStatusBadge';
import { Button } from '../common/Button';
import { formatDate, truncateUrl } from '../../lib/format';

interface SourceCardProps {
  source: Source;
  isSelected: boolean;
  onSelect: (source: Source) => void;
  onAsk: (source: Source) => void;
}

export function SourceCard({ source, isSelected, onSelect, onAsk }: SourceCardProps) {
  const chunkTotal = Math.max(source.chunkCount ?? 0, 0);

  return (
    <div
      className={`p-3.5 border rounded-lg cursor-pointer transition-colors ${
        isSelected
          ? 'border-primary-300 bg-primary-50'
          : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50'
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
      <div className="flex items-start justify-between gap-2 mb-1.5">
        <h3 className="text-sm font-semibold text-slate-800 leading-snug line-clamp-2">
          {source.title}
        </h3>
        <SourceStatusBadge status={source.status} />
      </div>

      <p className="text-xs text-slate-500 mb-2 truncate" title={source.url}>
        {truncateUrl(source.url, 48)}
      </p>

      <div className="flex items-center flex-wrap gap-x-2 gap-y-1 text-xs text-slate-500 mb-3">
        <span>{source.domain}</span>
        <span aria-hidden="true">•</span>
        <span>{formatDate(source.addedDate)}</span>
        {chunkTotal > 0 && (
          <>
            <span aria-hidden="true">•</span>
            <span>{chunkTotal} {chunkTotal === 1 ? 'chunk' : 'chunks'}</span>
          </>
        )}
        {source.documentId && (
          <>
            <span aria-hidden="true">•</span>
            <span className="font-mono text-slate-400" title={source.documentId}>
              {source.documentId.slice(0, 8)}…
            </span>
          </>
        )}
      </div>

      <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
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
      </div>
    </div>
  );
}
