import { describe, expect, it } from 'vitest';
import { userInitial } from './userInitial';

describe('userInitial', () => {
  it('uppercases the first letter of the email', () => {
    expect(userInitial('bubacarr@example.com')).toBe('B');
  });

  it('ignores leading whitespace', () => {
    expect(userInitial('  ada@example.com')).toBe('A');
  });

  it('falls back to a question mark when empty', () => {
    expect(userInitial('')).toBe('?');
    expect(userInitial('   ')).toBe('?');
  });
});
