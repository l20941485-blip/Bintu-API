import { describe, expect, it } from 'vitest';
import { citationColor } from './citationColor';

describe('citationColor', () => {
  it('is stable for the same ref', () => {
    expect(citationColor('S2')).toEqual(citationColor('S2'));
  });

  it('gives neighbouring refs different colours', () => {
    expect(citationColor('S1').text).not.toBe(citationColor('S2').text);
  });

  it('wraps around after the palette is used up', () => {
    expect(citationColor('S7')).toEqual(citationColor('S1'));
  });

  it('falls back to the first colour for unparseable refs', () => {
    expect(citationColor('')).toEqual(citationColor('S1'));
    expect(citationColor('S0')).toEqual(citationColor('S1'));
  });
});
