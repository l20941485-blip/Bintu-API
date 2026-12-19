import { describe, expect, it } from 'vitest';
import { findNeighbours } from './neighbours';

const mk = (id: string, index: number) => ({ chunkId: id, index, headingPath: '', excerpt: id });

describe('findNeighbours', () => {
  const chunks = [mk('c2', 2), mk('c0', 0), mk('c1', 1), mk('c3', 3)];

  it('finds previous and next by chunk index, not array order', () => {
    const r = findNeighbours(chunks, 'c1');
    expect(r?.prev?.chunkId).toBe('c0');
    expect(r?.next?.chunkId).toBe('c2');
  });

  it('returns null for a missing side at the ends', () => {
    expect(findNeighbours(chunks, 'c0')?.prev).toBeNull();
    expect(findNeighbours(chunks, 'c3')?.next).toBeNull();
  });

  it('returns null when the chunk is not in the list', () => {
    expect(findNeighbours(chunks, 'nope')).toBeNull();
  });

  it('does not bridge gaps in the index sequence', () => {
    const r = findNeighbours([mk('a', 0), mk('b', 5)], 'a');
    expect(r?.next).toBeNull();
  });
});
