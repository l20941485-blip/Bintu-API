import { useState } from 'react';
import { useSourceChunks } from '../../hooks/useSources';
import { findNeighbours } from './neighbours';

interface ChunkViewProps {
  label: string;
  index: number;
  headingPath: string;
  excerpt: string;
}

function ChunkView({ label, index, headingPath, excerpt }: ChunkViewProps) {
  return (
    <div className="rounded-xl border border-[#E2E8F0] dark:border-[#272C36] bg-white dark:bg-[#161920] p-3 space-y-1">
      <div className="font-mono text-xs text-[#64748B] dark:text-[#94A3B8]">
        {label} · chunk {index}
        {headingPath ? ` · ${headingPath}` : ''}
      </div>
      <p className="whitespace-pre-line break-words text-sm leading-relaxed text-[#475569] dark:text-[#CBD5E1]">
        {excerpt || 'No preview available.'}
      </p>
    </div>
  );
}

function Neighbours({ sourceId, chunkId }: { sourceId: string; chunkId: string }) {
  const { data, isLoading, isError, refetch } = useSourceChunks(sourceId);
  const note = 'text-xs text-[#64748B] dark:text-[#94A3B8]';

  if (isLoading) return <p className={note}>Loading neighbouring chunks…</p>;
  if (isError) {
    return (
      <p className={note}>
        Could not load neighbouring chunks.{' '}
        <button type="button" onClick={() => void refetch()} className="text-[#1A73E8] hover:underline">
          Retry
        </button>
      </p>
    );
  }
  if (!data) return <p className={note}>Neighbouring chunks are unavailable.</p>;

  const n = findNeighbours(data, chunkId);
  if (!n) {
    return (
      <p className={note}>
        This chunk is not in the source&apos;s current chunk list. The source may have been refreshed since this
        answer was written.
      </p>
    );
  }
  if (!n.prev && !n.next) return <p className={note}>This source has no neighbouring chunks.</p>;

  return (
    <div className="space-y-2">
      {n.prev && <ChunkView label="Previous" index={n.prev.index} headingPath={n.prev.headingPath} excerpt={n.prev.excerpt} />}
      {n.next && <ChunkView label="Next" index={n.next.index} headingPath={n.next.headingPath} excerpt={n.next.excerpt} />}
      <p className={note}>Previews from the source&apos;s chunk list, not the full chunk text.</p>
    </div>
  );
}

export function NeighbourSection({ sourceId, chunkId }: { sourceId: string; chunkId: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="no-print space-y-2">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="text-xs font-medium text-[#1A73E8] hover:underline"
      >
        {open ? 'Hide neighbouring chunks' : 'Show neighbouring chunks'}
      </button>
      {open && <Neighbours sourceId={sourceId} chunkId={chunkId} />}
    </div>
  );
}
