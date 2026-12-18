export interface HighlightParts {
  before: string;
  match: string;
  after: string;
}

const STOP = new Set([
  'the', 'and', 'for', 'are', 'was', 'were', 'with', 'that', 'this', 'from',
  'have', 'has', 'had', 'not', 'but', 'you', 'all', 'can', 'will', 'its',
]);

function tokens(text: string): Set<string> {
  const found = text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];
  return new Set(found.filter((t) => !STOP.has(t) && (t.length > 2 || /\d/.test(t))));
}

export function splitHighlight(excerpt: string, answer?: string): HighlightParts | null {
  if (!excerpt || !answer) return null;
  const answerTokens = tokens(answer.replace(/\[[A-Za-z0-9_-]+\]/g, ' '));
  if (answerTokens.size === 0) return null;

  const needed = Math.min(2, answerTokens.size);
  let best: { start: number; end: number; score: number } | null = null;
  const sentence = /[^.!?\n]+(?:[.!?]+|(?=\n)|$)/g;
  let m: RegExpExecArray | null;
  while ((m = sentence.exec(excerpt)) !== null) {
    if (m[0].length === 0) {
      sentence.lastIndex += 1;
      continue;
    }
    const own = tokens(m[0]);
    let score = 0;
    answerTokens.forEach((t) => {
      if (own.has(t)) score += 1;
    });
    if (score >= needed && (!best || score > best.score)) {
      best = { start: m.index, end: m.index + m[0].length, score };
    }
  }
  if (!best) return null;

  const raw = excerpt.slice(best.start, best.end);
  const lead = raw.length - raw.trimStart().length;
  const trail = raw.length - raw.trimEnd().length;
  const start = best.start + lead;
  const end = best.end - trail;
  if (end <= start) return null;
  return { before: excerpt.slice(0, start), match: excerpt.slice(start, end), after: excerpt.slice(end) };
}
