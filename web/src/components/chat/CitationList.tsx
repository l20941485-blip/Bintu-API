import type { Citation } from '../../types/citation';
import { CitationCard } from './CitationCard';

interface CitationListProps {
  citations: Citation[];
  answer?: string;
}

export function CitationList({ citations, answer }: CitationListProps) {
  if (citations.length === 0) return null;

  return (
    <div className="mt-4">
      <h4 className="text-sm font-semibold text-slate-700 mb-3">
        Citations ({citations.length})
      </h4>
      <div className="space-y-2">
        {citations.map((citation) => (
          <CitationCard key={`${citation.number}-${citation.chunkId ?? ''}-${citation.revisionId ?? ''}`} citation={citation} answer={answer} />
        ))}
      </div>
    </div>
  );
}
