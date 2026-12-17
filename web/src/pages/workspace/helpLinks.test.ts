import { describe, expect, it } from 'vitest';
import { HELP_LINKS } from './helpLinks';

describe('HELP_LINKS', () => {
  it('has unique ids and labels', () => {
    expect(new Set(HELP_LINKS.map((l) => l.id)).size).toBe(HELP_LINKS.length);
    expect(HELP_LINKS.every((l) => l.label.trim().length > 0)).toBe(true);
  });

  it('only uses https links or null', () => {
    expect(HELP_LINKS.every((l) => l.href === null || l.href.startsWith('https://'))).toBe(true);
  });
});
