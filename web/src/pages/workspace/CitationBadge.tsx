import { useId } from 'react';
import type { CitationItem } from './answerAdapter';
import { citationColor } from './citationColor';
import { hoverExcerpt } from './hoverExcerpt';

interface CitationBadgeProps {
  cite: CitationItem;
  answer?: string;
  onSelect: (sourceId: string, chunkId: string) => void;
}

export function CitationBadge({ cite, answer, onSelect }: CitationBadgeProps) {
  const tipId = useId();
  const color = citationColor(cite.ref);
  const ex = hoverExcerpt(cite.excerpt, answer);

  return (
    <span className="group relative inline-block align-baseline">
      <button
        type="button"
        data-cite-ref={cite.ref}
        data-source-id={cite.sourceId}
        data-chunk-id={cite.chunkId}
        aria-describedby={tipId}
        onClick={() => onSelect(cite.sourceId, cite.chunkId)}
        className={`cite-badge inline-flex items-center px-1.5 py-0.5 mx-0.5 rounded-md font-mono text-xs font-semibold ${color.bg} ${color.text} hover:ring-1 hover:ring-current transition-shadow cursor-pointer`}
      >
        [{cite.ref}]
      </button>
      <span
        id={tipId}
        role="tooltip"
        className="print:hidden pointer-events-none invisible absolute bottom-full left-0 z-50 mb-1 w-72 max-w-[80vw] whitespace-normal rounded-xl border border-[#E2E8F0] bg-white p-3 text-left text-xs font-normal leading-relaxed text-[#1E293B] opacity-0 shadow-lg transition-opacity group-hover:visible group-hover:opacity-100 group-focus-within:visible group-focus-within:opacity-100 dark:border-[#2C3240] dark:bg-[#161920] dark:text-[#E2E8F0]"
      >
        <span className={`block font-mono font-semibold ${color.text}`}>
          {cite.ref} · {cite.docName}
        </span>
        {cite.locator && (
          <span className="block text-[#64748B] dark:text-[#94A3B8]">{cite.locator}</span>
        )}
        <span className="mt-1.5 block">
          {ex.before}
          {ex.match && <mark className={`rounded px-0.5 text-inherit ${color.bg}`}>{ex.match}</mark>}
          {ex.after}
        </span>
      </span>
    </span>
  );
}
