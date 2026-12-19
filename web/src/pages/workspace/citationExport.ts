import type { SourceMetadata } from '../../types/citation';
import type { CitationItem } from './answerAdapter';
import { splitAuthorName } from './authorNames';

export interface SourceEntry {
  key: string;
  title: string;
  url: string;
  sections: string[];
  quotes: string[];
  metadata?: SourceMetadata;
}

export function dateStamp(date: Date): string {
  return date.toISOString().slice(0, 10);
}

export function isWebUrl(url: string): boolean {
  return /^https?:\/\//i.test(url);
}

export function uniqueSources(citations: CitationItem[]): SourceEntry[] {
  const map = new Map<string, SourceEntry>();
  for (const c of citations) {
    const id = c.sourceId || c.sourceUrl || c.docName;
    let entry = map.get(id);
    if (!entry) {
      entry = {
        key: `src${map.size + 1}`,
        title: c.sourceMetadata?.title?.trim() || c.docName || c.sourceUrl || 'Untitled source',
        url: c.sourceUrl ?? '',
        sections: [],
        quotes: [],
      };
      map.set(id, entry);
    }
    if (!entry.metadata && c.sourceMetadata) entry.metadata = c.sourceMetadata;
    if (c.locator && c.locator !== 'Document' && !entry.sections.includes(c.locator)) {
      entry.sections.push(c.locator);
    }
    const quote = c.excerpt.replace(/\s+/g, ' ').trim();
    if (quote && !entry.quotes.includes(quote)) entry.quotes.push(quote);
  }
  return [...map.values()];
}

function bibEscape(text: string): string {
  return text
    .replace(/[\\{}&%$#_]/g, (ch) => `\\${ch}`)
    .replace(/\^/g, '\\^{}')
    .replace(/~/g, '\\~{}');
}

function authorsOf(meta?: SourceMetadata): string[] {
  return (meta?.authors ?? []).map((name) => name.trim()).filter(Boolean);
}

export function toBibTeX(citations: CitationItem[], accessed = new Date()): string {
  return uniqueSources(citations)
    .map((s) => {
      const meta = s.metadata;
      const authors = authorsOf(meta);
      const container = meta?.container?.trim();
      const fields = [`  title = {${bibEscape(s.title)}}`];
      if (authors.length) fields.push(`  author = {${authors.map(bibEscape).join(' and ')}}`);
      if (meta?.year) fields.push(`  year = {${meta.year}}`);
      if (container) fields.push(`  journal = {${bibEscape(container)}}`);
      if (meta?.doi) fields.push(`  doi = {${meta.doi.replace(/[{}]/g, '')}}`);
      if (isWebUrl(s.url)) {
        fields.push(`  url = {${s.url}}`);
        fields.push(`  urldate = {${dateStamp(accessed)}}`);
      }
      if (s.sections.length) fields.push(`  note = {${bibEscape(`Sections: ${s.sections.join('; ')}`)}}`);
      return `@${container ? 'article' : 'misc'}{${s.key},\n${fields.join(',\n')}\n}`;
    })
    .join('\n\n');
}

export function toRIS(citations: CitationItem[], accessed = new Date()): string {
  const stamp = dateStamp(accessed).replace(/-/g, '/');
  return uniqueSources(citations)
    .map((s) => {
      const meta = s.metadata;
      const container = meta?.container?.trim();
      const lines = [`TY  - ${container ? 'JOUR' : isWebUrl(s.url) ? 'ELEC' : 'GEN'}`, `TI  - ${s.title}`];
      for (const author of authorsOf(meta)) {
        const { family, given } = splitAuthorName(author);
        lines.push(`AU  - ${given ? `${family}, ${given}` : family}`);
      }
      if (meta?.year) lines.push(`PY  - ${meta.year}`);
      if (container) lines.push(`T2  - ${container}`);
      if (meta?.doi) lines.push(`DO  - ${meta.doi}`);
      if (isWebUrl(s.url)) {
        lines.push(`UR  - ${s.url}`);
        lines.push(`Y2  - ${stamp}/`);
      }
      if (s.sections.length) lines.push(`N1  - Sections: ${s.sections.join('; ')}`);
      lines.push('ER  - ');
      return lines.join('\n');
    })
    .join('\n\n');
}

export function toCSLJSON(citations: CitationItem[], accessed = new Date()): string {
  const [y, m, d] = dateStamp(accessed).split('-').map(Number);
  const items = uniqueSources(citations).map((s) => {
    const meta = s.metadata;
    const authors = authorsOf(meta);
    const container = meta?.container?.trim();
    return {
      id: s.key,
      type: container ? 'article-journal' : isWebUrl(s.url) ? 'webpage' : 'document',
      title: s.title,
      ...(authors.length ? { author: authors.map((name) => {
            const { family, given } = splitAuthorName(name);
            return given ? { family, given } : { literal: name };
          }) } : {}),
      ...(meta?.year ? { issued: { 'date-parts': [[meta.year]] } } : {}),
      ...(container ? { 'container-title': container } : {}),
      ...(meta?.doi ? { DOI: meta.doi } : {}),
      ...(isWebUrl(s.url) ? { URL: s.url, accessed: { 'date-parts': [[y, m, d]] } } : {}),
      ...(s.sections.length ? { note: `Sections: ${s.sections.join('; ')}` } : {}),
    };
  });
  return JSON.stringify(items, null, 2);
}
