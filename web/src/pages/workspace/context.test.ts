import { describe, expect, it } from 'vitest';
import { trimContext } from './context';

describe('trimContext', () => {
  it('leaves short context unchanged', () => {
    const r = trimContext({ before: 'Intro. ', match: 'Cited.', after: ' Outro.' });
    expect(r).toEqual({ before: 'Intro. ', after: ' Outro.', clipped: false });
  });

  it('clips long leading context from the left on a word boundary', () => {
    const before = 'abcdefghij '.repeat(30);
    const r = trimContext({ before, match: 'm', after: '' }, 25);
    expect(r.clipped).toBe(true);
    expect(r.before.startsWith('\u2026')).toBe(true);
    expect(before.endsWith(r.before.slice(1))).toBe(true);
    expect(r.before.slice(1).trimStart()).toMatch(/^abcdefghij/);
  });

  it('clips long trailing context from the right on a word boundary', () => {
    const after = ' abcdefghij'.repeat(30);
    const r = trimContext({ before: '', match: 'm', after }, 25);
    expect(r.clipped).toBe(true);
    expect(r.after.endsWith('\u2026')).toBe(true);
    expect(after.startsWith(r.after.slice(0, -1))).toBe(true);
    expect(r.after.length).toBeLessThanOrEqual(26);
  });
});
