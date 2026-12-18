import type { CitationItem } from './answerAdapter';
import { dateStamp, toBibTeX, toCSLJSON, toRIS } from './citationExport';

const FORMATS = [
  { label: 'BibTeX', ext: 'bib', mime: 'application/x-bibtex', build: toBibTeX },
  { label: 'RIS', ext: 'ris', mime: 'application/x-research-info-systems', build: toRIS },
  { label: 'CSL-JSON', ext: 'json', mime: 'application/vnd.citationstyles.csl+json', build: toCSLJSON },
] as const;

function download(filename: string, mime: string, content: string) {
  const url = URL.createObjectURL(new Blob([content], { type: `${mime};charset=utf-8` }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function ExportCitations({ evidence }: { evidence: CitationItem[] }) {
  if (evidence.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-2 print:hidden" role="group" aria-label="Export references">
      <span className="text-xs text-[#64748B] dark:text-[#94A3B8]">Export references</span>
      {FORMATS.map((format) => (
        <button
          key={format.label}
          type="button"
          onClick={() =>
            download(
              `bintu-references-${dateStamp(new Date())}.${format.ext}`,
              format.mime,
              format.build(evidence),
            )
          }
          className="text-xs font-medium px-2.5 py-1 rounded-lg border border-[#E2E8F0] dark:border-[#272C36] hover:border-[#94A3B8]"
        >
          {format.label}
        </button>
      ))}
    </div>
  );
}
