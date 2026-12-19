import { describe, expect, it } from 'vitest';
import { formatAnswerText } from './answerText';

describe('formatAnswerText', () => {
  it('turns an infobox row into label: value', () => {
    expect(formatAnswerText('• Mayor | Abass Fall ( PASTEF)')).toBe('Mayor: Abass Fall (PASTEF)');
  });
  it('leaves prose and citation markers alone', () => {
    const text = 'The mayor is elected by the council [1].';
    expect(formatAnswerText(text)).toBe(text);
  });
  it('leaves multi-column table rows and separators alone', () => {
    expect(formatAnswerText('| Name | Role |')).toBe('| Name | Role |');
    expect(formatAnswerText('--- | ---')).toBe('--- | ---');
    expect(formatAnswerText('A | B | C')).toBe('A | B | C');
  });
});
