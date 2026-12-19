import { useState } from 'react';
import type { CitationItem } from './answerAdapter';
import { splitHighlight } from './highlight';
import { trimContext } from './context';
import { citationColor } from './citationColor';
import { describeSource } from '../../lib/citationMeta';
import { ExportCitations } from './ExportCitations';
import { NeighbourSection } from './NeighbourChunks';

interface Props {
  evidence: CitationItem[];
  selected: CitationItem | null;
  onSelect: (citation: CitationItem) => void;
  answer?: string;
}

const STATUS_LABEL: Record<CitationItem['verification'], string> = {
  verified: 'Verified',
  source_unavailable: 'Source unavailable',
  unverified: 'Unverified',
};

const ORIGIN_LABEL: Record<CitationItem['origin'], string> = {
  exact_source_span: 'Exact source span',
  chunk_evidence: 'Chunk evidence',
  bounded_excerpt: 'Bounded excerpt',
};

function HighlightedExcerpt({ excerpt, answer }: { excerpt: string; answer?: string }) {
  const [expanded, setExpanded] = useState(false);
  if (!excerpt) return <>No quote returned for this citation.</>;
  const parts = splitHighlight(excerpt, answer);
  if (!parts) return <>{excerpt}</>;
  const trimmed = trimContext(parts);
  const view = expanded ? parts : trimmed;
  return (
    <>
      <span className={expanded ? '' : 'text-[#64748B] dark:text-[#94A3B8]'}>{view.before}</span>
      <mark className="rounded px-0.5 bg-[#1A73E8]/20 text-inherit">{parts.match}</mark>
      <span className={expanded ? '' : 'text-[#64748B] dark:text-[#94A3B8]'}>{view.after}</span>
      {trimmed.clipped && (
        <span className="block mt-2">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            className="text-xs font-medium text-[#1A73E8] hover:underline"
          >
            {expanded ? 'Hide surrounding text' : 'Show surrounding text'}
          </button>
        </span>
      )}
    </>
  );
}

export function CitationInspector({ evidence, selected, onSelect, answer }: Props) {
  const reference = describeSource(selected?.sourceMetadata);
  return (
    <>
      <div
        id="activeChunkPanel"
        className="print-avoid-break rounded-2xl border border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] p-4 space-y-2.5"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#1A73E8]">
            Active Citation &amp; Metadata
          </span>
          <span className="font-mono text-xs px-2 py-0.5 rounded-full bg-[#1A73E8]/10 text-[#1A73E8]">
            {selected ? STATUS_LABEL[selected.verification] : '—'}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2.5 text-sm leading-relaxed bg-white dark:bg-[#161920] border border-[#E2E8F0] dark:border-[#272C36] rounded-xl p-3">
          <div>
            <span className="text-[#64748B] dark:text-[#94A3B8] block">Source</span>
            <span className="font-medium truncate block">{selected?.docName ?? 'None'}</span>
          </div>
          <div>
            <span className="text-[#64748B] dark:text-[#94A3B8] block">Origin</span>
            <span className="font-mono font-medium block">{selected ? ORIGIN_LABEL[selected.origin] : '—'}</span>
          </div>
          <div>
            <span className="text-[#64748B] dark:text-[#94A3B8] block">Location</span>
            <span className="font-mono font-medium truncate block">{selected?.locator ?? '—'}</span>
          </div>
          <div>
            <span className="text-[#64748B] dark:text-[#94A3B8] block">Chunk ID</span>
            <span className="font-mono font-medium truncate block">{selected?.chunkId ?? '—'}</span>
          </div>
          {reference && (
            <div className="col-span-2">
              <span className="text-[#64748B] dark:text-[#94A3B8] block">Reference</span>
              <span className="font-medium block break-words">
                {reference.text}
                {reference.text && reference.doiUrl && ' · '}
                {reference.doiUrl && (
                  <a
                    href={reference.doiUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-[#1A73E8] underline"
                  >
                    DOI
                  </a>
                )}
              </span>
            </div>
          )}
        </div>

        <div className="whitespace-pre-line break-words text-sm leading-relaxed text-[#1E293B] dark:text-[#E2E8F0] bg-white dark:bg-[#161920] border border-[#E2E8F0] dark:border-[#272C36] rounded-xl p-3">
          {selected
            ? <HighlightedExcerpt key={`${selected.ref}-${selected.chunkId}`} excerpt={selected.excerpt} answer={answer} />
            : 'Click any citation badge ([S1]) in an answer to inspect its evidence.'}
        </div>
          {selected && (
            <NeighbourSection key={`${selected.ref}-${selected.chunkId}`} sourceId={selected.sourceId} chunkId={selected.chunkId} />
          )}
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold tracking-wide text-[#334155] dark:text-[#CBD5E1]">
            Evidence in this answer
          </h3>
          <span className="font-mono text-sm text-[#64748B] dark:text-[#94A3B8]">
            {evidence.length} cited
          </span>
        </div>
        <div className="space-y-2">
          <ExportCitations evidence={evidence} />
          {evidence.map((c) => (
            <div
              key={`${c.ref}-${c.chunkId}`}
              onClick={() => onSelect(c)}
              className={`inspector-chk-card print-avoid-break p-3.5 rounded-2xl border text-sm leading-relaxed cursor-pointer transition-all ${
                selected?.chunkId === c.chunkId && selected?.ref === c.ref
                  ? 'chunk-active-highlight border-[#1A73E8]'
                  : 'border-[#E2E8F0] dark:border-[#272C36] bg-[#F8FAFD] dark:bg-[#12151C] hover:border-[#94A3B8]'
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-1">
                <span className={`font-mono text-sm font-semibold ${citationColor(c.ref).text}`}>
                  {c.ref} · {c.locator}
                </span>
                <span className="font-mono text-sm text-[#64748B] dark:text-[#94A3B8]">
                  {STATUS_LABEL[c.verification]}
                </span>
              </div>
              <p className="leading-relaxed text-[#1E293B] dark:text-[#E2E8F0]">{c.excerpt}</p>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
