/** Shared window-rule cases, also run by pytest (tests/test_golden.py). See tests/golden/README.md. */
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

import { toHhmm, toMinutes } from './time';
import { FreeSlot, courtWindows } from './windows';

interface GoldenCase {
  name: string;
  date: string;
  now: string;
  courts: { short: string; slots: FreeSlot[] }[];
  filters: { duration: number; from: string | null; to: string | null };
  expected: { court: string; start: string; end: string; since: string | null }[];
}

const GOLDEN_DIR = join(process.cwd(), '..', 'tests', 'golden');
const files = readdirSync(GOLDEN_DIR).filter((name) => name.endsWith('.json')).sort();

const key = (w: GoldenCase['expected'][number]) => `${w.court}|${w.start}|${w.end}|${w.since}`;

/** "2026-11-30T11:20:00+01:00" and "2026-11-30T10:20:00Z" are the same instant. */
const instant = (since: string | null) => (since === null ? null : new Date(since).toISOString());

describe('golden window cases', () => {
  it('has the shared cases', () => {
    expect(files.length).toBeGreaterThanOrEqual(8);
  });

  for (const file of files) {
    const c: GoldenCase = JSON.parse(readFileSync(join(GOLDEN_DIR, file), 'utf-8'));
    it(`${file}: ${c.name}`, () => {
      const earliest = toMinutes(c.now.slice(11, 16));
      const from = c.filters.from === null ? null : toMinutes(c.filters.from);
      const to = c.filters.to === null ? null : toMinutes(c.filters.to);

      const actual = c.courts.flatMap((court) =>
        courtWindows(court.slots, c.filters.duration, { earliest, from, to }).map((w) => ({
          court: court.short,
          start: toHhmm(w.start),
          end: toHhmm(w.end),
          since: instant(w.since),
        })),
      );
      const expected = c.expected.map((w) => ({ ...w, since: instant(w.since) }));

      expect(actual.map(key).sort()).toEqual(expected.map(key).sort());
    });
  }
});
