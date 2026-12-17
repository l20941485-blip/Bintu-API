import { describe, expect, it } from 'vitest';
import { HELP_LINKS } from './helpLinks';

describe('HELP_LINKS', () => {
  it('has unique ids and non-empty labels', () => {
    expect(new Set(HELP_LINKS.map((l) => l.id)).size).toBe(HELP_LINKS.length);
    expect(HELP_LINKS.every((l) => l.label.trim().length > 0)).toBe(true);
  });

  it('uses root-relative in-app paths', () => {
    expect(HELP_LINKS.filter((l) => l.to).every((l) => l.to!.startsWith('/'))).toBe(true);
  });

  it('uses https for external links', () => {
    expect(HELP_LINKS.filter((l) => l.href).every((l) => l.href!.startsWith('https://'))).toBe(true);
  });
});
