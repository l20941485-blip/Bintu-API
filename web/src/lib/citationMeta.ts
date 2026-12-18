import type { SourceMetadata } from '../types/citation';

const MAX_LISTED_AUTHORS = 3;
const DOI_PATTERN = /^10\.\d{4,9}\/\S+$/;

export interface SourceDescription {
  text: string;
  doiUrl?: string;
}

export function describeSource(meta?: SourceMetadata | null): SourceDescription | null {
  if (!meta) return null;

  const authors = (meta.authors ?? []).map((name) => name.trim()).filter(Boolean);
  const authorText =
    authors.length > MAX_LISTED_AUTHORS
      ? `${authors[0]} et al.`
      : authors.join('; ');

  const parts: string[] = [];
  if (authorText) {
    parts.push(meta.year ? `${authorText} (${meta.year})` : authorText);
  } else if (meta.year) {
    parts.push(String(meta.year));
  }
  if (meta.container?.trim()) parts.push(meta.container.trim());

  const doi = meta.doi?.trim();
  const doiUrl = doi && DOI_PATTERN.test(doi) ? `https://doi.org/${encodeURI(doi)}` : undefined;

  const text = parts.join('. ');
  if (!text && !doiUrl) return null;
  return { text, doiUrl };
}
