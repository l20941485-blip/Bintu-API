export function focusExcerpt(
  quote: string,
  answer: string | undefined,
  radius = 80
): { text: string; focused: boolean } {
  const q = quote.replace(/\s+/g, ' ').trim();
  const a = (answer ?? '').replace(/\s+/g, ' ').trim();
  if (!q || !a) return { text: q, focused: false };

  const candidates = [a, ...a.split(/(?<=[.!?])\s+(?=[A-Z])/)].filter((s) => s.length >= 20);
  for (const s of candidates) {
    const at = q.indexOf(s);
    if (at >= 0) {
      const start = Math.max(0, at - radius);
      const end = Math.min(q.length, at + s.length + radius);
      return {
        text: `${start > 0 ? '…' : ''}${q.slice(start, end)}${end < q.length ? '…' : ''}`,
        focused: true,
      };
    }
  }
  return { text: q, focused: false };
}
