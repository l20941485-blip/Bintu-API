import { describe, expect, it } from 'vitest';
import { splitHighlight } from './highlight';

const PAGE =
  '## Page 2 1. Safety Rules All staff must wear a high-visibility vest outside the main building. ' +
  'Fire drills take place on the first Monday of every month at 09:30. ' +
  'Drones are prohibited within 500 metres of the station.';

describe('splitHighlight', () => {
  it('finds the sentence that supports the answer', () => {
    const parts = splitHighlight(PAGE, 'Drones are prohibited within 500 metres of the station.');
    expect(parts?.match).toBe('Drones are prohibited within 500 metres of the station.');
    expect((parts?.before ?? '') + parts?.match + (parts?.after ?? '')).toBe(PAGE);
  });

  it('matches an infobox row against a label: value answer', () => {
    const parts = splitHighlight('Government\n• Mayor | Abass Fall ( PASTEF)\nArea', 'Mayor: Abass Fall (PASTEF) [S1]');
    expect(parts?.match).toBe('• Mayor | Abass Fall ( PASTEF)');
  });

  it('returns null without an answer or a good match', () => {
    expect(splitHighlight(PAGE, undefined)).toBeNull();
    expect(splitHighlight(PAGE, 'Bananas grow in warm climates')).toBeNull();
  });
});
