import { describe, expect, it } from 'vitest';
import type { CitationItem } from './answerAdapter';
import { toBibTeX, toCSLJSON, toRIS, uniqueSources } from './citationExport';

const base: CitationItem = {
  ref: 'S1',
  sourceId: 'doc-1',
  chunkId: 'c1',
  docName: 'Errors & Exceptions',
  format: 'web',
  locator: '8.2. Exceptions',
  sourceUrl: 'https://docs.python.org/3/tutorial/errors.html',
  excerpt: 'Errors detected during execution are called exceptions.',
  verification: 'verified',
  origin: 'exact_source_span',
};
const second: CitationItem = { ...base, ref: 'S2', chunkId: 'c2', locator: '8.3. Handling Exceptions' };
const when = new Date('2026-12-18T09:00:00Z');

describe('citationExport', () => {
  it('merges citations from the same source into one entry', () => {
    const entries = uniqueSources([base, second]);
    expect(entries).toHaveLength(1);
    expect(entries[0].sections).toEqual(['8.2. Exceptions', '8.3. Handling Exceptions']);
  });

  it('writes BibTeX with escaped characters and access date', () => {
    const out = toBibTeX([base], when);
    expect(out).toContain('@misc{src1,');
    expect(out).toContain('title = {Errors \\& Exceptions}');
    expect(out).toContain('urldate = {2026-12-18}');
  });

  it('writes RIS', () => {
    const out = toRIS([base], when);
    expect(out).toContain('TY  - ELEC');
    expect(out).toContain('UR  - https://docs.python.org/3/tutorial/errors.html');
    expect(out).toContain('Y2  - 2026/12/18/');
    expect(out.trim().endsWith('ER  -')).toBe(true);
  });

  it('writes CSL-JSON', () => {
    const parsed = JSON.parse(toCSLJSON([base], when));
    expect(parsed[0].type).toBe('webpage');
    expect(parsed[0].accessed['date-parts'][0]).toEqual([2026, 12, 18]);
  });

  it('omits url when the source has none', () => {
    const out = toBibTeX([{ ...base, sourceUrl: undefined }], when);
    expect(out).not.toContain('url =');
  });
});
