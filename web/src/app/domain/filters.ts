/** What the user can filter by; everything is applied in the browser (NFR-07). */

export const TIMES_OF_DAY = ['morning', 'midday', 'afterwork', 'evening'] as const;
export type TimeOfDay = (typeof TIMES_OF_DAY)[number];

export const DURATIONS = [30, 60, 90, 120, 150, 180, 210, 240] as const;
export const DAY_RANGES = [7, 14] as const;
export type DayRange = (typeof DAY_RANGES)[number];

export interface Filters {
  /** window length in minutes, 30…240 in 30-min steps */
  duration: number;
  days: DayRange;
  /** enabled times of day; never empty */
  timesOfDay: readonly TimeOfDay[];
  /** exact hour range in minutes, or null */
  from: number | null;
  to: number | null;
  /** true: the hour filters also apply at weekends (`weekend=filter`); default false = whole day at weekends */
  weekendFilter: boolean;
}

export const DEFAULT_FILTERS: Filters = {
  duration: 60,
  days: 7,
  timesOfDay: TIMES_OF_DAY,
  from: null,
  to: null,
  weekendFilter: false,
};

/** BR-5: a window's time of day is decided by its start time. */
export function timeOfDay(startMinutes: number): TimeOfDay {
  if (startMinutes < 12 * 60) return 'morning';
  if (startMinutes < 17 * 60) return 'midday';
  if (startMinutes < 21 * 60) return 'afterwork';
  return 'evening';
}

/** The hour range is shorter than the window: the form shows a hint and nothing can match. */
export function rangeTooShort(filters: Filters): boolean {
  const from = filters.from ?? 0;
  const to = filters.to ?? 24 * 60;
  return to - from < filters.duration;
}
