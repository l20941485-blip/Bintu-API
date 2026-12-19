import { useState } from 'react';
import type { Citation } from '../../types/citation';
import { truncateText } from '../../lib/format';
import { Badge } from '../common/Badge';
import { focusExcerpt } from '../../lib/excerpt';
import { describeSource } from '../../lib/citationMeta';

const VERIFICATION_LABELS: Record<string, string> = {
  verified: 'Quote verified',
  unverified: 'Quote not verified',
  source_unavailable: 'Source unavailable',
};

interface CitationCardProps {
  citation: Citation;
  answer?: string;
}

export function CitationCard({ citation, answer }: CitationCardProps) {
  const [showProvenance, setShowProvenance] = useState(false);
  const excerpt = focusExcerpt(citation.excerpt, answer);
  const source = describeSource(citation.sourceMetadata);

  const hasSpan =
    typeof citation.charStart === 'number' && typeof citation.charEnd === 'number';
  const hasProvenanceMeta = Boolean(
    citation.chunkId ||
      citation.revisionId ||
      citation.documentId ||
      citation.citationOrigin ||
      hasSpan ||
      (citation.canonicalUrl && citation.canonicalUrl !== citation.sourceUrl)
  );

  return (
    <div
      id={`citation-${citation.number}`}
      className="p-4 border border-slate-200 rounded-lg bg-slate-50 transition-shadow"
      tabIndex={0}
      role="article"
      aria-label={`Citation ${citation.number}`}
    >
      <div className="flex items-start gap-3">
        <span className="flex-shrink-0 inline-flex items-center justify-center w-6 h-6 rounded-full bg-primary-100 text-primary-700 text-xs font-bold">
          {citation.number}
        </span>
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2 mb-0.5">
            {citation.sourceTitle !== citation.sourceUrl && (
              <h4 className="text-sm font-semibold text-slate-800 break-all">
                {citation.sourceTitle}
              </h4>
            )}
            {citation.verificationStatus && (
              <Badge
                variant={
                  citation.verificationStatus === 'verified'
                    ? 'success'
                    : citation.verificationStatus === 'unverified'
                      ? 'error'
                      : 'warning'
                }
              >
                {VERIFICATION_LABELS[citation.verificationStatus] ?? citation.verificationStatus}
              </Badge>
            )}
          </div>

          {source && (
            <p className="text-xs text-slate-600 mb-1">
              {source.text}
              {source.text && source.doiUrl && ' · '}
              {source.doiUrl && (
                <a
                  href={source.doiUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary-600 hover:text-primary-700 underline"
                >
                  DOI
                </a>
              )}
            </p>
          )}

          {citation.headingPath && (
            <p className="text-xs text-slate-500 mb-1">
              Section: {citation.headingPath}
            </p>
          )}

          <p className="text-sm text-slate-600 italic mb-1">
            &ldquo;{excerpt.focused ? excerpt.text : truncateText(excerpt.text, 200)}&rdquo;
          </p>
          {!excerpt.focused && citation.citationOrigin === 'chunk_evidence' && (
            <p className="text-xs text-slate-400 mb-2">Start of retrieved passage</p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <a
              href={citation.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-primary-600 hover:text-primary-700 underline break-all"
            >
              {citation.sourceUrl}
            </a>

            {hasProvenanceMeta && (
              <button
                type="button"
                onClick={() => setShowProvenance((prev) => !prev)}
                className="text-xs font-medium text-slate-600 hover:text-slate-900 underline"
                aria-expanded={showProvenance}
              >
                {showProvenance ? 'Hide provenance' : 'Inspect provenance'}
              </button>
            )}
          </div>

          {showProvenance && (
            <dl className="mt-3 pt-3 border-t border-slate-200 grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1.5 text-xs text-slate-600">
              {citation.citationOrigin && (
                <div>
                  <dt className="font-medium text-slate-500 inline">Origin: </dt>
                  <dd className="inline font-mono">{citation.citationOrigin}</dd>
                </div>
              )}
              {hasSpan && (
                <div>
                  <dt className="font-medium text-slate-500 inline">Span: </dt>
                  <dd className="inline font-mono">
                    {citation.charStart}–{citation.charEnd}
                  </dd>
                </div>
              )}
              {citation.chunkId && (
                <div className="sm:col-span-2">
                  <dt className="font-medium text-slate-500 inline">Chunk ID: </dt>
                  <dd className="inline font-mono break-all">{citation.chunkId}</dd>
                </div>
              )}
              {citation.revisionId && (
                <div className="sm:col-span-2">
                  <dt className="font-medium text-slate-500 inline">Revision ID: </dt>
                  <dd className="inline font-mono break-all">{citation.revisionId}</dd>
                </div>
              )}
              {citation.documentId && (
                <div className="sm:col-span-2">
                  <dt className="font-medium text-slate-500 inline">Document ID: </dt>
                  <dd className="inline font-mono break-all">{citation.documentId}</dd>
                </div>
              )}
              {citation.canonicalUrl && (
                <div className="sm:col-span-2">
                  <dt className="font-medium text-slate-500 inline">Source URL: </dt>
                  <dd className="inline font-mono break-all">{citation.canonicalUrl}</dd>
                </div>
              )}
            </dl>
          )}
        </div>
      </div>
    </div>
  );
}
