import { DEFAULT_FILTERS, rangeTooShort, timeOfDay } from './filters';
import { toMinutes } from './time';

describe('time of day (BR-5)', () => {
  it.each([
    ['07:00', 'morning'],
    ['11:30', 'morning'],
    ['12:00', 'midday'],
    ['16:30', 'midday'],
    ['17:00', 'afterwork'],
    ['20:30', 'afterwork'],
    ['21:00', 'evening'],
    ['22:30', 'evening'],
  ])('a window starting at %s is %s', (start, expected) => {
    expect(timeOfDay(toMinutes(start))).toBe(expected);
  });
});

describe('hour range validation', () => {
  it('flags a range shorter than the window', () => {
    expect(rangeTooShort({ ...DEFAULT_FILTERS, duration: 120, from: toMinutes('20:00'), to: toMinutes('21:30') })).toBe(true);
    expect(rangeTooShort({ ...DEFAULT_FILTERS, duration: 90, from: toMinutes('20:00'), to: toMinutes('21:30') })).toBe(false);
    expect(rangeTooShort(DEFAULT_FILTERS)).toBe(false);
  });
});
