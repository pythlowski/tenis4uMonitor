/** API data + filters + now → what the page shows: days → facility rows → start-time chips. */
import { components } from '../api/api-types';
import { Filters, TimeOfDay, timeOfDay } from './filters';
import { LocalNow, isWeekend } from './time';
import { courtWindows } from './windows';

export type Availability = components['schemas']['AvailabilityDto'];
export type Facility = components['schemas']['FacilityDto'];

export interface ChipCourt {
  short: string;
  name: string;
  /** when this court's window became free (null = unknown/old) */
  since: string | null;
}

export interface Chip {
  start: number;
  end: number;
  timeOfDay: TimeOfDay;
  courts: ChipCourt[];
}

export type RowState = 'ok' | 'none' | 'nodata';

export interface FacilityRow {
  id: string;
  name: string;
  bookingUrl: string;
  /** ok: has chips; none: nothing free that day ("brak wolnych"); nodata: never fetched ("brak danych") */
  state: RowState;
  chips: Chip[];
}

export interface DayView {
  date: string;
  isToday: boolean;
  isWeekend: boolean;
  /** no chips at any facility: shown as one collapsed line "brak wolnych kortów" */
  empty: boolean;
  rows: FacilityRow[];
}

export interface FacilityStatus {
  id: string;
  name: string;
  bookingUrl: string;
  fetchedAt: string | null;
}

export function facilityStatuses(data: Availability | undefined): FacilityStatus[] {
  return (data?.facilities ?? []).map((f) => ({ id: f.id, name: f.name, bookingUrl: f.booking_url, fetchedAt: f.fetched_at }));
}

function chipsFor(facility: Facility, date: string, filters: Filters, now: LocalNow): Chip[] {
  const day = facility.days.find((d) => d.date === date);
  if (!day) return [];
  const hourFilters = filters.weekendFilter || !isWeekend(date);
  const options = {
    earliest: date === now.date ? now.minutes : null,
    from: hourFilters ? filters.from : null,
    to: hourFilters ? filters.to : null,
  };

  const byStart = new Map<number, Chip>();
  for (const court of day.courts) {
    for (const window of courtWindows(court.slots, filters.duration, options)) {
      const tod = timeOfDay(window.start);
      if (hourFilters && !filters.timesOfDay.includes(tod)) continue;
      let chip = byStart.get(window.start);
      if (!chip) {
        chip = { start: window.start, end: window.end, timeOfDay: tod, courts: [] };
        byStart.set(window.start, chip);
      }
      chip.courts.push({ short: court.short, name: court.name, since: window.since });
    }
  }
  return [...byStart.values()].sort((a, b) => a.start - b.start);
}

/** The days to show: today and the following days, `filters.days` in total (US-8). */
export function buildDays(data: Availability | undefined, filters: Filters, now: LocalNow): DayView[] {
  if (!data || data.facilities.length === 0) return [];
  const dates = data.facilities[0].days.map((d) => d.date).filter((date) => date >= now.date).slice(0, filters.days);

  return dates.map((date) => {
    const rows: FacilityRow[] = data.facilities.map((facility) => {
      const chips = facility.fetched_at === null ? [] : chipsFor(facility, date, filters, now);
      const state: RowState = facility.fetched_at === null ? 'nodata' : chips.length ? 'ok' : 'none';
      return { id: facility.id, name: facility.name, bookingUrl: facility.booking_url, state, chips };
    });
    return {
      date,
      isToday: date === now.date,
      isWeekend: isWeekend(date),
      empty: rows.every((row) => row.chips.length === 0),
      rows,
    };
  });
}

/** Whether anything at all matches (for the "no free courts for these settings" hint). */
export function hasAnyChip(days: DayView[]): boolean {
  return days.some((day) => !day.empty);
}
