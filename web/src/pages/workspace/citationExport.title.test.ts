import { describe, expect, it } from 'vitest';
import type { CitationItem } from './answerAdapter';
import { toBibTeX, toCSLJSON, toRIS } from './citationExport';

const item: CitationItem = {
  ref: 'S1',
  sourceId: 'doc-1',
  chunkId: 'c1',
  docName: 'Real Title | PLOS One',
  format: 'web',
  locator: 'Introduction',
  sourceUrl: 'https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0308266',
  excerpt: 'Example excerpt.',
  verification: 'verified',
  origin: 'exact_source_span',
  sourceMetadata: { title: 'Real Title', container: 'PLOS ONE', year: 2024 },
};
const when = new Date('2026-12-18T09:00:00Z');

describe('article title from metadata', () => {
  it('prefers the metadata title in every format', () => {
    expect(toBibTeX([item], when)).toContain('title = {Real Title}');
    expect(toRIS([item], when)).toContain('TI  - Real Title\n');
    expect(JSON.parse(toCSLJSON([item], when))[0].title).toBe('Real Title');
  });

  it('falls back to the document name without a metadata title', () => {
    const out = toBibTeX([{ ...item, sourceMetadata: undefined }], when);
    expect(out).toContain('title = {Real Title | PLOS One}');
  });
});
