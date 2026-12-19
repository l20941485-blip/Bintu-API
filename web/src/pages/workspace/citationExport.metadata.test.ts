import { describe, expect, it } from 'vitest';
import type { CitationItem } from './answerAdapter';
import { toBibTeX, toCSLJSON, toRIS } from './citationExport';

const when = new Date('2026-12-18T00:00:00Z');

const paper: CitationItem = {
  ref: 'S1',
  sourceId: 'd1',
  chunkId: 'c1',
  docName: 'River forecasting',
  format: 'pdf',
  locator: 'Methods',
  sourceUrl: 'https://example.org/paper',
  excerpt: 'a quote',
  verification: 'verified',
  origin: 'exact_source_span',
  sourceMetadata: {
    authors: ['Jane Smith', 'Li Wei'],
    year: 2021,
    doi: '10.1000/xyz123',
    container: 'Journal of Rivers',
  },
};

const page: CitationItem = {
  ...paper,
  ref: 'S2',
  sourceId: 'd2',
  docName: 'A web page',
  sourceUrl: 'https://example.org/page',
  sourceMetadata: undefined,
};

describe('citation export with source metadata', () => {
  it('writes a BibTeX article for sources with a container and a misc entry otherwise', () => {
    const bib = toBibTeX([paper, page], when);
    expect(bib).toContain('@article{src1,');
    expect(bib).toContain('author = {Jane Smith and Li Wei}');
    expect(bib).toContain('year = {2021}');
    expect(bib).toContain('journal = {Journal of Rivers}');
    expect(bib).toContain('doi = {10.1000/xyz123}');
    expect(bib).toContain('@misc{src2,');
  });

  it('writes RIS journal records with authors, year, container and DOI', () => {
    const ris = toRIS([paper, page], when);
    expect(ris).toContain('TY  - JOUR');
    expect(ris).toContain('AU  - Smith, Jane');
    expect(ris).toContain('AU  - Wei, Li');
    expect(ris).toContain('PY  - 2021');
    expect(ris).toContain('T2  - Journal of Rivers');
    expect(ris).toContain('DO  - 10.1000/xyz123');
    expect(ris).toContain('TY  - ELEC');
  });

  it('writes CSL-JSON with split authors, issued year, container and DOI', () => {
    const items = JSON.parse(toCSLJSON([paper, page], when));
    expect(items[0].type).toBe('article-journal');
    expect(items[0].author).toEqual([
      { family: 'Smith', given: 'Jane' },
      { family: 'Wei', given: 'Li' },
    ]);
    expect(items[0].issued).toEqual({ 'date-parts': [[2021]] });
    expect(items[0]['container-title']).toBe('Journal of Rivers');
    expect(items[0].DOI).toBe('10.1000/xyz123');
    expect(items[1].type).toBe('webpage');
    expect(items[1]).not.toHaveProperty('DOI');
  });

  it('uses metadata from any citation of the same source', () => {
    const bare: CitationItem = { ...paper, sourceMetadata: undefined };
    expect(toBibTeX([bare, paper], when)).toContain('year = {2021}');
  });
});
