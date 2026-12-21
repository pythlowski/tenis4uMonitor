import { DEFAULT_FILTERS } from './filters';
import { parseUrl, serializeUrl } from './url-state';

describe('URL state', () => {
  it('gives the defaults for an empty URL and serialises them to nothing', () => {
    const state = parseUrl('');
    expect(state).toEqual({ filters: DEFAULT_FILTERS, lang: null });
    expect(serializeUrl(state)).toBe('');
  });

  it('round-trips every setting', () => {
    const search = '?duration=90&days=14&tod=afterwork,evening&from=17:00&to=22:30&weekend=filter&lang=en';
    const state = parseUrl(search);
    expect(state.filters).toEqual({
      duration: 90,
      days: 14,
      timesOfDay: ['afterwork', 'evening'],
      from: 17 * 60,
      to: 22 * 60 + 30,
      weekendFilter: true,
    });
    expect(state.lang).toBe('en');
    expect(serializeUrl(state)).toBe(search);
  });

  it('resets each invalid value on its own and keeps the valid ones', () => {
    const state = parseUrl('?duration=17&days=10&tod=morning,lunch&from=7:5&lang=de&to=21:00');
    expect(state.filters).toEqual({ ...DEFAULT_FILTERS, to: 21 * 60 });
    expect(state.lang).toBeNull();
  });

  it('ignores a range whose start is not before its end', () => {
    expect(parseUrl('?from=20:00&to=18:00').filters).toMatchObject({ from: null, to: null });
  });

  it('accepts 24:00 as the end of the range but not off-grid hours', () => {
    expect(parseUrl('?to=24:00').filters.to).toBe(24 * 60);
    expect(parseUrl('?to=21:15').filters.to).toBeNull();
  });

  it('keeps parameters it does not own, e.g. the phase 2 facility list', () => {
    const state = parseUrl('?f=tenis4u:104&duration=120');
    expect(serializeUrl(state, '?f=tenis4u:104&duration=120')).toBe('?f=tenis4u:104&duration=120');
    expect(serializeUrl({ ...state, filters: DEFAULT_FILTERS }, '?f=tenis4u:104&duration=120')).toBe('?f=tenis4u:104');
  });

  it('orders times of day canonically', () => {
    expect(parseUrl('?tod=evening,morning').filters.timesOfDay).toEqual(['morning', 'evening']);
  });
});
