import type { HighlightParts } from './highlight';

const ELLIPSIS = '\u2026';

function clipStart(text: string, max: number): { text: string; clipped: boolean } {
  if (text.length <= max) return { text, clipped: false };
  let cut = text.slice(text.length - max);
  if (!/\s/.test(text[text.length - max - 1])) {
    const sp = cut.search(/\s/);
    if (sp >= 0) cut = cut.slice(sp);
  }
  return { text: ELLIPSIS + cut.trimStart(), clipped: true };
}

function clipEnd(text: string, max: number): { text: string; clipped: boolean } {
  if (text.length <= max) return { text, clipped: false };
  let cut = text.slice(0, max);
  if (!/\s/.test(text[max])) {
    const idx = cut.search(/\s\S*$/);
    if (idx > 0) cut = cut.slice(0, idx);
  }
  return { text: cut.trimEnd() + ELLIPSIS, clipped: true };
}

export function trimContext(parts: HighlightParts, max = 120) {
  const b = clipStart(parts.before, max);
  const a = clipEnd(parts.after, max);
  return { before: b.text, after: a.text, clipped: b.clipped || a.clipped };
}
