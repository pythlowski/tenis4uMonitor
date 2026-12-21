import { resolveLang } from './language';
import { warsawNow, weekday } from './time';

describe('language resolution (AC-10.1, AC-10.3, AC-10.4)', () => {
  it('prefers the URL', () => {
    expect(resolveLang('en', 'pl', ['pl-PL'])).toBe('en');
  });

  it('then the remembered choice', () => {
    expect(resolveLang(null, 'en', ['pl-PL'])).toBe('en');
  });

  it('ignores unsupported values', () => {
    expect(resolveLang('de', 'fr', ['pl'])).toBe('pl');
  });

  it('then the browser: Polish gives pl, anything else en', () => {
    expect(resolveLang(null, null, ['pl-PL', 'en'])).toBe('pl');
    expect(resolveLang(null, null, ['de-DE', 'pl'])).toBe('en');
  });

  it('falls back to Polish when the browser language is unknown', () => {
    expect(resolveLang(null, null, [])).toBe('pl');
  });
});

describe('Warsaw time', () => {
  it('converts the browser clock to Warsaw wall-clock time', () => {
    expect(warsawNow(new Date('2026-12-04T22:30:00Z'))).toEqual({ date: '2026-12-04', minutes: 23 * 60 + 30 });
    expect(warsawNow(new Date('2026-12-04T23:30:00Z'))).toEqual({ date: '2026-12-05', minutes: 30 });
    expect(warsawNow(new Date('2026-07-01T10:00:00Z')).minutes).toBe(12 * 60); // summer time
  });

  it('knows the weekday of a calendar date', () => {
    expect(weekday('2026-12-05')).toBe(6);
  });
});
