/** Times are handled as minutes since local midnight in Europe/Warsaw (all facilities are in Poland). */

export const TIMEZONE = 'Europe/Warsaw';
export const SLOT_MINUTES = 30;

/** "16:30" → 990. "24:00" is allowed as the end of the day (1440). */
export function toMinutes(hhmm: string): number {
  const match = /^(\d{2}):(\d{2})$/.exec(hhmm);
  if (!match) return NaN;
  const hours = Number(match[1]);
  const minutes = Number(match[2]);
  if (minutes > 59 || hours > 24 || (hours === 24 && minutes !== 0)) return NaN;
  return hours * 60 + minutes;
}

/** 990 → "16:30" (24-hour, AC-10.6). */
export function toHhmm(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}

export interface LocalNow {
  /** YYYY-MM-DD in Warsaw */
  date: string;
  /** minutes since Warsaw midnight */
  minutes: number;
}

const NOW_FORMAT = new Intl.DateTimeFormat('en-CA', {
  timeZone: TIMEZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

/** The browser clock converted to Warsaw wall-clock time. */
export function warsawNow(instant: Date = new Date()): LocalNow {
  const parts = Object.fromEntries(NOW_FORMAT.formatToParts(instant).map((p) => [p.type, p.value]));
  return {
    date: `${parts['year']}-${parts['month']}-${parts['day']}`,
    minutes: Number(parts['hour']) * 60 + Number(parts['minute']),
  };
}

/** 0 = Sunday … 6 = Saturday, for a YYYY-MM-DD calendar date. */
export function weekday(date: string): number {
  return new Date(`${date}T12:00:00Z`).getUTCDay();
}

export function isWeekend(date: string): boolean {
  const day = weekday(date);
  return day === 0 || day === 6;
}
