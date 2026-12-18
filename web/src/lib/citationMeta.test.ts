import { describe, expect, it } from 'vitest';
import { describeSource } from './citationMeta';

describe('describeSource', () => {
  it('formats authors, year, container and a DOI link', () => {
    expect(
      describeSource({
        authors: ['Jane Smith', 'Li Wei'],
        year: 2021,
        container: 'Journal of Rivers',
        doi: '10.1000/xyz123',
      }),
    ).toEqual({
      text: 'Jane Smith; Li Wei (2021). Journal of Rivers',
      doiUrl: 'https://doi.org/10.1000/xyz123',
    });
  });

  it('abbreviates long author lists', () => {
    const result = describeSource({ authors: ['A One', 'B Two', 'C Three', 'D Four'] });
    expect(result?.text).toBe('A One et al.');
  });

  it('does not link values that are not DOIs', () => {
    expect(describeSource({ doi: 'not a doi', year: 2020 })).toEqual({ text: '2020', doiUrl: undefined });
  });

  it('returns null when there is nothing to show', () => {
    expect(describeSource(undefined)).toBeNull();
    expect(describeSource({})).toBeNull();
  });
});
