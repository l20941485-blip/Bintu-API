import { splitHighlight } from './highlight';

export interface HoverExcerpt {
  before: string;
  match: string;
  after: string;
}

const clipEnd = (text: string, max: number) =>
  text.length > max ? `${text.slice(0, max).trimEnd()}…` : text;

const clipStart = (text: string, max: number) =>
  text.length > max ? `…${text.slice(text.length - max).trimStart()}` : text;

export function hoverExcerpt(
  excerpt: string,
  answer?: string,
  context = 80,
  max = 260
): HoverExcerpt {
  const parts = splitHighlight(excerpt, answer);
  if (!parts) return { before: '', match: '', after: clipEnd(excerpt.trim(), max) };
  return {
    before: clipStart(parts.before, context),
    match: clipEnd(parts.match, max),
    after: clipEnd(parts.after, context),
  };
}
