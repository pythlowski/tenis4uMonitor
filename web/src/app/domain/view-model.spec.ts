import { DEFAULT_FILTERS, Filters } from './filters';
import { toMinutes } from './time';
import { Availability, buildDays, hasAnyChip } from './view-model';

// 2026-12-04 is a Friday, 2026-12-05 a Saturday
const NOW = { date: '2026-12-04', minutes: toMinutes('12:00') };

function slots(...starts: string[]) {
  return starts.map((start) => ({ start, since: null }));
}

function data(): Availability {
  return {
    timezone: 'Europe/Warsaw',
    slot_minutes: 30,
    facilities: [
      {
        id: 'tenis4u:104',
        name: 'Fame Sport Club',
        booking_url: 'https://book/fame',
        fetched_at: '2026-12-04T11:55:00+01:00',
        days: [
          { date: '2026-12-03', courts: [{ name: 'Badminton 1', short: 'b1', slots: slots('17:00', '17:30') }] },
          {
            date: '2026-12-04',
            courts: [
              { name: 'Badminton 4', short: 'b4', slots: slots('09:00', '09:30', '17:00', '17:30', '18:00') },
              { name: 'Badminton 5', short: 'b5', slots: slots('17:00', '17:30') },
            ],
          },
          { date: '2026-12-05', courts: [{ name: 'Badminton 1', short: 'b1', slots: slots('09:00', '09:30') }] },
          { date: '2026-12-06', courts: [] },
        ],
      },
      {
        id: 'twojtenis:x',
        name: 'Błonia Sport',
        booking_url: 'https://book/blonia',
        fetched_at: null,
        days: [
          { date: '2026-12-03', courts: [] },
          { date: '2026-12-04', courts: [] },
          { date: '2026-12-05', courts: [] },
          { date: '2026-12-06', courts: [] },
        ],
      },
    ],
  };
}

const filters = (overrides: Partial<Filters> = {}): Filters => ({ ...DEFAULT_FILTERS, ...overrides });

describe('view model', () => {
  it('starts at today and groups courts free at the same start into one chip', () => {
    const [today] = buildDays(data(), filters(), NOW);
    expect(today.date).toBe('2026-12-04');
    expect(today.isToday).toBe(true);
    const fame = today.rows[0];
    expect(fame.state).toBe('ok');
    // 09:00 is in the past (now 12:00): hidden (BR-3)
    expect(fame.chips.map((c) => [c.start, c.courts.map((court) => court.short)])).toEqual([
      [toMinutes('17:00'), ['b4', 'b5']],
      [toMinutes('17:30'), ['b4']],
    ]);
    expect(fame.chips[0].timeOfDay).toBe('afterwork');
  });

  it('marks a never-fetched facility as having no data', () => {
    const [today] = buildDays(data(), filters(), NOW);
    expect(today.rows[1]).toMatchObject({ name: 'Błonia Sport', state: 'nodata', chips: [] });
  });

  it('keeps days without free slots, collapsed', () => {
    const days = buildDays(data(), filters(), NOW);
    expect(days.map((d) => d.date)).toEqual(['2026-12-04', '2026-12-05', '2026-12-06']);
    expect(days[2].empty).toBe(true);
    expect(days[2].rows[0].state).toBe('none');
  });

  it('limits the number of days', () => {
    expect(buildDays(data(), filters({ days: 7 }), NOW).length).toBe(3); // the data only has 3 days from today
  });

  it('applies times of day on weekdays but shows the whole day at weekends by default', () => {
    const eveningOnly = filters({ timesOfDay: ['evening'] });
    const [friday, saturday] = buildDays(data(), eveningOnly, NOW);
    expect(friday.empty).toBe(true);
    expect(saturday.isWeekend).toBe(true);
    expect(saturday.rows[0].chips.map((c) => c.start)).toEqual([toMinutes('09:00')]);

    const [, saturdayFiltered] = buildDays(data(), { ...eveningOnly, weekendFilter: true }, NOW);
    expect(saturdayFiltered.empty).toBe(true);
  });

  it('applies the exact hour range', () => {
    const [today] = buildDays(data(), filters({ from: toMinutes('17:30'), to: toMinutes('19:00') }), NOW);
    expect(today.rows[0].chips.map((c) => c.start)).toEqual([toMinutes('17:30')]);
  });

  it('reports when nothing matches at all', () => {
    expect(hasAnyChip(buildDays(data(), filters({ duration: 240 }), NOW))).toBe(false);
    expect(hasAnyChip(buildDays(data(), filters(), NOW))).toBe(true);
  });

  it('gives nothing before the data has loaded', () => {
    expect(buildDays(undefined, filters(), NOW)).toEqual([]);
  });
});
