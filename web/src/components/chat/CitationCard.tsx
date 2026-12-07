import type { Citation } from '../../types/citation';
import { truncateText } from '../../lib/format';

interface CitationCardProps {
  citation: Citation;
}

export function CitationCard({ citation }: CitationCardProps) {
  return (
    <div
      id={`citation-${citation.number}`}
      className="p-4 border border-slate-200 rounded-lg bg-slate-50"
      tabIndex={0}
      role="article"
      aria-label={`Citation ${citation.number}`}
    >
      <div className="flex items-start gap-3">
        <span className="flex-shrink-0 inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary-100 text-primary-700 text-xs font-bold">
          {citation.number}
        </span>
        <div className="flex-1 min-w-0">
          <h4 className="text-sm font-semibold text-slate-800 mb-0.5">
            {citation.sourceTitle}
          </h4>
          {citation.headingPath && (
            <p className="text-xs text-slate-500 mb-1">
              Section: {citation.headingPath}
            </p>
          )}
          <p className="text-sm text-slate-600 italic mb-2">
            &ldquo;{truncateText(citation.excerpt, 150)}&rdquo;
          </p>
          <a
            href={citation.sourceUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-primary-600 hover:text-primary-700 underline break-all"
          >
            {citation.sourceUrl}
          </a>
        </div>
      </div>
    </div>
  );
}
