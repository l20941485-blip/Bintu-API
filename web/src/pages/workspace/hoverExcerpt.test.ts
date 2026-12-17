import { describe, expect, it } from 'vitest';
import { hoverExcerpt } from './hoverExcerpt';

describe('hoverExcerpt', () => {
  it('highlights the supporting sentence', () => {
    const r = hoverExcerpt(
      'Dakar is the capital of Senegal. The city sits on a peninsula.',
      'Dakar is the capital of Senegal [S1]'
    );
    expect(r.match).toContain('capital');
    expect(r.after).toContain('peninsula');
  });

  it('clips long leading context with an ellipsis', () => {
    const r = hoverExcerpt(
      `${'Filler text. '.repeat(30)}Dakar is the capital of Senegal.`,
      'Dakar is the capital of Senegal [S1]'
    );
    expect(r.before.startsWith('…')).toBe(true);
    expect(r.before.length).toBeLessThanOrEqual(81);
  });

  it('falls back to a clipped plain excerpt without an answer', () => {
    const r = hoverExcerpt('word '.repeat(100));
    expect(r.match).toBe('');
    expect(r.after.endsWith('…')).toBe(true);
    expect(r.after.length).toBeLessThanOrEqual(261);
  });
});
