import { describe, expect, it } from 'vitest';
import type { Source } from '../../types/source';
import { filterSources } from './filterSources';

const make = (overrides: Partial<Source>): Source => ({
  id: '1',
  documentId: 'd1',
  title: 'Title',
  url: 'https://example.com/a',
  domain: 'example.com',
  status: 'Ready',
  addedDate: '2026-01-01T00:00:00Z',
  updatedDate: '2026-01-01T00:00:00Z',
  chunkCount: null,
  revisionCount: null,
  finalUrl: null,
  ...overrides,
});

describe('filterSources', () => {
  it('returns everything for an empty query', () => {
    const items = [make({ id: 'a' }), make({ id: 'b' })];
    expect(filterSources(items, '  ')).toHaveLength(2);
  });

  it('matches title, domain and url case-insensitively', () => {
    const items = [
      make({ id: 'a', title: 'Rust Book' }),
      make({ id: 'b', domain: 'docs.python.org', url: 'https://docs.python.org/3' }),
      make({ id: 'c', title: 'Other' }),
    ];
    expect(filterSources(items, 'RUST').map((s) => s.id)).toEqual(['a']);
    expect(filterSources(items, 'python').map((s) => s.id)).toEqual(['b']);
  });

  it('sorts newest first and puts invalid dates last', () => {
    const items = [
      make({ id: 'old', updatedDate: '2026-01-01T00:00:00Z' }),
      make({ id: 'bad', updatedDate: 'not a date' }),
      make({ id: 'new', updatedDate: '2026-06-01T00:00:00Z' }),
    ];
    expect(filterSources(items, '').map((s) => s.id)).toEqual(['new', 'old', 'bad']);
  });

  it('does not mutate the input', () => {
    const items = [make({ id: 'a', updatedDate: '2026-01-01T00:00:00Z' }), make({ id: 'b', updatedDate: '2026-06-01T00:00:00Z' })];
    filterSources(items, '');
    expect(items.map((s) => s.id)).toEqual(['a', 'b']);
  });
});
