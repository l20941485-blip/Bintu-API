import { useParams, Link } from 'react-router-dom';
import { useSourceDetail, useSourceChunks } from '../hooks/useSources';
import { SourceStatusBadge } from '../components/sources/SourceStatusBadge';
import { Button } from '../components/common/Button';
import { ErrorAlert } from '../components/common/ErrorAlert';
import { LoadingSkeleton } from '../components/common/LoadingSkeleton';
import { formatDate } from '../lib/format';

export function SourceDetailPage() {
  const { sourceId } = useParams<{ sourceId: string }>();
  const { data: source, isLoading, isError, refetch } = useSourceDetail(sourceId || '');
  const { data: chunks } = useSourceChunks(sourceId || '');

  if (isLoading) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-8">
        <LoadingSkeleton lines={8} />
      </div>
    );
  }

  if (isError || !source) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-8">
        <ErrorAlert
          message="Source not found or failed to load."
          onRetry={() => refetch()}
        />
        <Link
          to="/"
          className="inline-block mt-4 text-sm text-primary-600 hover:underline"
        >
          ← Back to research
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <Link
        to="/"
        className="inline-block mb-6 text-sm text-primary-600 hover:underline"
      >
        ← Back to research
      </Link>

      <div className="space-y-6">
        <div>
          <div className="flex items-start justify-between gap-4 mb-2">
            <h1 className="text-2xl font-bold text-slate-800">{source.title}</h1>
            <SourceStatusBadge status={source.status} />
          </div>
          <a
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm text-primary-600 hover:underline break-all"
          >
            {source.url}
          </a>
        </div>

        <div className="grid grid-cols-2 gap-4 p-4 border border-slate-200 rounded-lg bg-slate-50">
          <div>
            <dt className="text-xs font-medium text-slate-500">Document ID</dt>
            <dd className="text-sm text-slate-700 font-mono mt-0.5">
              {source.documentId || '—'}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500">Added Date</dt>
            <dd className="text-sm text-slate-700 mt-0.5">
              {formatDate(source.addedDate)}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500">Chunk Count</dt>
            <dd className="text-sm text-slate-700 mt-0.5">{source.chunkCount}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500">Domain</dt>
            <dd className="text-sm text-slate-700 mt-0.5">{source.domain}</dd>
          </div>
        </div>

        {source.summary && (
          <div>
            <h2 className="text-sm font-semibold text-slate-700 mb-1">Summary</h2>
            <p className="text-sm text-slate-600 leading-relaxed">{source.summary}</p>
          </div>
        )}

        <div className="flex items-center gap-3">
          <Button variant="primary" disabled={source.status !== 'Ready'}>
            Ask about this source
          </Button>
          <Button variant="secondary" disabled={source.status === 'Processing'}>
            Refresh
          </Button>
          <Button variant="ghost" className="text-red-600 hover:bg-red-50">
            Delete
          </Button>
        </div>

        {chunks && chunks.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-slate-700 mb-3">
              Chunk Preview ({chunks.length} chunks)
            </h2>
            <div className="space-y-3">
              {chunks.map((chunk) => (
                <div
                  key={chunk.index}
                  className="p-4 border border-slate-200 rounded-lg bg-white"
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm font-semibold text-slate-700">
                      Chunk {chunk.index}
                    </span>
                    <span className="text-xs text-slate-400 bg-slate-100 px-2 py-0.5 rounded">
                      {chunk.tokenCount} tokens
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mb-2 font-medium">
                    {chunk.headingPath}
                  </p>
                  <p className="text-sm text-slate-700 leading-relaxed">
                    {chunk.excerpt}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
