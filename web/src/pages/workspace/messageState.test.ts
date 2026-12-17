import { describe, expect, it } from 'vitest';
import { answerState, badgeLabel } from './messageState';

describe('answerState', () => {
  it('treats plain messages as answered', () => {
    expect(answerState({})).toBe('answered');
  });
  it('separates abstentions from errors', () => {
    expect(answerState({ abstained: true })).toBe('abstained');
    expect(answerState({ isError: true })).toBe('error');
  });
  it('lets an error win if both flags are set', () => {
    expect(answerState({ abstained: true, isError: true })).toBe('error');
  });
});

describe('badgeLabel', () => {
  it('uses a fixed label for abstentions', () => {
    expect(badgeLabel('abstained', 'Abstained · whatever')).toBe('Not enough evidence');
  });
  it('keeps the error and answer labels', () => {
    expect(badgeLabel('error', 'Needs a source')).toBe('Needs a source');
    expect(badgeLabel('error')).toBe('Request failed');
    expect(badgeLabel('answered', 'Verified citations')).toBe('Verified citations');
    expect(badgeLabel('answered')).toBe('Grounded');
  });
});
