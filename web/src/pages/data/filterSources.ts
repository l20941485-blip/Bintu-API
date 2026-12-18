import type { Source } from '../../types/source';

function time(value: string): number {
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? 0 : parsed;
}

export function filterSources(sources: Source[], query: string): Source[] {
  const needle = query.trim().toLowerCase();
  const matches = needle
    ? sources.filter((s) => [s.title, s.domain, s.url].some((v) => v.toLowerCase().includes(needle)))
    : sources;
  return [...matches].sort((a, b) => time(b.updatedDate) - time(a.updatedDate));
}
