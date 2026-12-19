import { describe, expect, it } from 'vitest';
import type { CitationItem } from './answerAdapter';
import { toBibTeX, toCSLJSON, toRIS } from './citationExport';

const upload: CitationItem = {
  ref: 'S1',
  sourceId: 'doc-up',
  chunkId: 'c1',
  docName: 'Seasonal River Flow Forecasting with Gradient Boosting',
  format: 'pdf',
  locator: 'Page 1',
  sourceUrl: 'upload://bintu-test-paper.pdf',
  excerpt: 'Across 18 monitoring stations, the model reduced error by 23 percent.',
  verification: 'verified',
  origin: 'exact_source_span',
  sourceMetadata: { authors: ['Jane Smith', 'Li Wei'], doi: '10.5555/bintu.2026.001' },
};
const when = new Date('2026-12-18T09:00:00Z');

describe('uploaded sources', () => {
  it('omits url and urldate from BibTeX but keeps doi and authors', () => {
    const out = toBibTeX([upload], when);
    expect(out).not.toContain('upload://');
    expect(out).not.toContain('urldate');
    expect(out).toContain('author = {Jane Smith and Li Wei}');
    expect(out).toContain('doi = {10.5555/bintu.2026.001}');
  });

  it('omits UR and Y2 from RIS and uses GEN', () => {
    const out = toRIS([upload], when);
    expect(out).toContain('TY  - GEN');
    expect(out).not.toContain('upload://');
    expect(out).not.toContain('Y2  -');
    expect(out).toContain('DO  - 10.5555/bintu.2026.001');
  });

  it('omits URL and accessed from CSL-JSON and uses document', () => {
    const [item] = JSON.parse(toCSLJSON([upload], when));
    expect(item.type).toBe('document');
    expect(item.URL).toBeUndefined();
    expect(item.accessed).toBeUndefined();
    expect(item.DOI).toBe('10.5555/bintu.2026.001');
  });
});
