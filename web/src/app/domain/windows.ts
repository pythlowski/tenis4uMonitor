/**
 * Window rules (PRD BR-1–BR-3, ADR-0004), mirrored in Python (src/availability.py) and checked
 * against the shared cases in tests/golden/.
 */
import { SLOT_MINUTES, toMinutes } from './time';

export interface FreeSlot {
  /** HH:MM */
  start: string;
  /** ISO instant with offset, or null = already free at the first fetch */
  since: string | null;
}

export interface Window {
  /** minutes since midnight */
  start: number;
  end: number;
  since: string | null;
}

export interface WindowOptions {
  /** windows starting before this minute are hidden (BR-3); only for today */
  earliest?: number | null;
  /** hour range the window must fit entirely */
  from?: number | null;
  to?: number | null;
}

/** The latest of the known `since` values, or null if none is known. */
export function latestSince(values: (string | null)[]): string | null {
  let best: string | null = null;
  for (const value of values) {
    if (value !== null && (best === null || Date.parse(value) > Date.parse(best))) best = value;
  }
  return best;
}

/**
 * Windows of exactly `duration` minutes on ONE court: runs of consecutive free slots. A window may
 * start at every slot from which enough consecutive slots follow (the 30-minute step).
 */
export function courtWindows(slots: FreeSlot[], duration: number, options: WindowOptions = {}): Window[] {
  const count = duration / SLOT_MINUTES;
  if (!Number.isInteger(count) || count <= 0) return [];
  const from = options.from ?? null;
  const to = options.to ?? null;
  const earliest = options.earliest ?? null;

  const usable = slots
    .map((slot) => ({ start: toMinutes(slot.start), since: slot.since }))
    .filter((slot) => (from === null || slot.start >= from) && (to === null || slot.start + SLOT_MINUTES <= to))
    .sort((a, b) => a.start - b.start);

  const windows: Window[] = [];
  for (let i = 0; i + count <= usable.length; i++) {
    const start = usable[i].start;
    if (usable[i + count - 1].start - start !== (count - 1) * SLOT_MINUTES) continue; // a gap inside
    if (earliest !== null && start < earliest) continue;
    const since = latestSince(usable.slice(i, i + count).map((slot) => slot.since));
    windows.push({ start, end: start + duration, since });
  }
  return windows;
}
