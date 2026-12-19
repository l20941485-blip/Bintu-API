export interface ChunkLike {
  chunkId: string;
  index: number;
  headingPath: string;
  excerpt: string;
}

export interface Neighbours<T extends ChunkLike> {
  current: T;
  prev: T | null;
  next: T | null;
}

export function findNeighbours<T extends ChunkLike>(chunks: T[], chunkId: string): Neighbours<T> | null {
  const current = chunks.find((c) => c.chunkId === chunkId);
  if (!current) return null;
  const prev = chunks.find((c) => c.index === current.index - 1) ?? null;
  const next = chunks.find((c) => c.index === current.index + 1) ?? null;
  return { current, prev, next };
}
