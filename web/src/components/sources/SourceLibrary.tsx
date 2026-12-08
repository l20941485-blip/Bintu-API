import { useState, useMemo } from 'react';
import type { Source } from '../../types/source';
import { SourceCard } from './SourceCard';
import { AddSourceForm } from './AddSourceForm';
import { Input } from '../common/Input';
import { EmptyState } from '../common/EmptyState';
import { ErrorAlert } from '../common/ErrorAlert';
import { CardSkeleton } from '../common/LoadingSkeleton';
import { useSources } from '../../hooks/useSources';

interface SourceLibraryProps {
  selectedSource: Source | null;
  onSelectSource: (source: Source) => void;
  onAskSource: (source: Source) => void;
}

export function SourceLibrary({ selectedSource, onSelectSource, onAskSource }: SourceLibraryProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const { data: sources, isLoading, isError, refetch } = useSources();

  const filteredSources = useMemo(() => {
    if (!sources) return [];
    if (!searchQuery.trim()) return sources;

    const query = searchQuery.toLowerCase();
    return sources.filter(
      (s) =>
        s.title.toLowerCase().includes(query) ||
        s.url.toLowerCase().includes(query) ||
        s.domain.toLowerCase().includes(query)
    );
  }, [sources, searchQuery]);

  return (
    <div className="flex flex-col h-full bg-white">
      <div className="p-4 border-b border-slate-200">
        <h2 className="text-sm font-semibold text-slate-800 mb-3">Source Library</h2>
        <AddSourceForm />
      </div>

      <div className="p-3 border-b border-slate-200 bg-slate-50/50">
        <Input
          placeholder="Filter sources…"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          aria-label="Filter sources"
        />
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2.5" role="list" aria-label="Sources">
        {isLoading && (
          <>
            <CardSkeleton />
            <CardSkeleton />
            <CardSkeleton />
          </>
        )}

        {isError && (
          <ErrorAlert
            message="Failed to load sources."
            onRetry={() => refetch()}
          />
        )}

        {!isLoading && !isError && filteredSources.length === 0 && (
          <EmptyState
            icon="📄"
            title="No sources yet"
            description={searchQuery ? 'No sources match your filter.' : 'Add a URL to begin.'}
          />
        )}

        {filteredSources.map((source) => (
          <SourceCard
            key={source.id}
            source={source}
            isSelected={selectedSource?.id === source.id}
            onSelect={onSelectSource}
            onAsk={onAskSource}
          />
        ))}
      </div>
    </div>
  );
}
