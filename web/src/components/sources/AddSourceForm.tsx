import { useState } from 'react';
import { Input } from '../common/Input';
import { Button } from '../common/Button';
import { validateUrl } from '../../lib/validation';
import { useAddSource } from '../../hooks/useSources';
import { useToast } from '../common/Toast';
import type { SourceIngestOptions } from '../../types/source';

function parseOptionalInt(raw: string): number | undefined {
  const trimmed = raw.trim();
  if (!trimmed) return undefined;
  const parsed = Number.parseInt(trimmed, 10);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : undefined;
}

export function AddSourceForm() {
  const [url, setUrl] = useState('');
  const [error, setError] = useState<string | undefined>();
  const [showOptions, setShowOptions] = useState(false);
  const [maxTokens, setMaxTokens] = useState('');
  const [overlapTokens, setOverlapTokens] = useState('');
  const addSource = useAddSource();
  const { showToast } = useToast();

  const buildOptions = (): SourceIngestOptions | undefined => {
    const opts: SourceIngestOptions = {};
    const parsedMax = parseOptionalInt(maxTokens);
    const parsedOverlap = parseOptionalInt(overlapTokens);

    if (parsedMax !== undefined) opts.max_tokens = parsedMax;
    if (parsedOverlap !== undefined) opts.overlap_tokens = parsedOverlap;

    return Object.keys(opts).length > 0 ? opts : undefined;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    const validation = validateUrl(url);
    if (!validation.success) {
      setError(validation.error);
      return;
    }

    setError(undefined);
    const options = buildOptions();

    addSource.mutate(
      { url, options },
      {
        onSuccess: () => {
          showToast('Source added.', 'success');
          setUrl('');
        },
        onError: (err) => {
          const message =
            err instanceof Error && err.message
              ? err.message
              : 'Failed to add source.';
          showToast(message, 'error');
        },
      }
    );
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setUrl(e.target.value);
    if (error) setError(undefined);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-2">
      <div className="flex gap-2">
        <div className="flex-1">
          <Input
            placeholder="https://example.com/article"
            value={url}
            onChange={handleChange}
            error={error}
            aria-label="Source URL"
          />
        </div>
        <Button
          type="submit"
          isLoading={addSource.isPending}
          disabled={!url.trim()}
        >
          Add source
        </Button>
      </div>

      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => setShowOptions((prev) => !prev)}
          className="text-xs font-medium text-slate-600 hover:text-slate-900 underline"
          aria-expanded={showOptions}
        >
          {showOptions ? 'Hide extraction options' : 'Extraction & chunking options'}
        </button>
      </div>

      {showOptions && (
        <div className="p-3 rounded-lg border border-slate-200 bg-slate-50 grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
          <label className="space-y-1">
            <span className="block font-medium text-slate-600">Max tokens</span>
            <input
              type="number"
              min={100}
              max={50000}
              placeholder="1000"
              value={maxTokens}
              onChange={(e) => setMaxTokens(e.target.value)}
              className="w-full px-2.5 py-1.5 rounded border border-slate-300 bg-white text-slate-800"
            />
          </label>

          <label className="space-y-1">
            <span className="block font-medium text-slate-600">Overlap tokens</span>
            <input
              type="number"
              min={0}
              max={1000}
              placeholder="0"
              value={overlapTokens}
              onChange={(e) => setOverlapTokens(e.target.value)}
              className="w-full px-2.5 py-1.5 rounded border border-slate-300 bg-white text-slate-800"
            />
          </label>
        </div>
      )}
    </form>
  );
}
