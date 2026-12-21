/**
 * Settings in the URL (FR-07): flat query parameters, defaults omitted, invalid values reset one by
 * one, unknown parameters kept. See docs/tech-design.md §5.4.
 */
import { DAY_RANGES, DEFAULT_FILTERS, DURATIONS, DayRange, Filters, TIMES_OF_DAY, TimeOfDay } from './filters';
import { SLOT_MINUTES, toHhmm, toMinutes } from './time';

export const LANGS = ['pl', 'en'] as const;
export type Lang = (typeof LANGS)[number];

const OWN_PARAMS = ['duration', 'days', 'tod', 'from', 'to', 'weekend', 'lang'];

export interface UrlState {
  filters: Filters;
  lang: Lang | null;
}

function parseHour(value: string | null): number | null {
  if (value === null) return null;
  const minutes = toMinutes(value);
  return Number.isNaN(minutes) || minutes % SLOT_MINUTES !== 0 ? null : minutes;
}

export function parseLang(value: string | null): Lang | null {
  return (LANGS as readonly string[]).includes(value ?? '') ? (value as Lang) : null;
}

export function parseUrl(search: string): UrlState {
  const params = new URLSearchParams(search);
  const filters: Filters = { ...DEFAULT_FILTERS };

  const duration = Number(params.get('duration'));
  if ((DURATIONS as readonly number[]).includes(duration)) filters.duration = duration;

  const days = Number(params.get('days'));
  if ((DAY_RANGES as readonly number[]).includes(days)) filters.days = days as DayRange;

  const tod = params.get('tod');
  if (tod !== null) {
    const parts = tod.split(',');
    const valid = parts.every((part) => (TIMES_OF_DAY as readonly string[]).includes(part));
    if (valid && parts.length > 0) {
      filters.timesOfDay = TIMES_OF_DAY.filter((t) => parts.includes(t));
    }
  }

  const from = parseHour(params.get('from'));
  const to = parseHour(params.get('to'));
  if (from === null || to === null || from < to) {
    filters.from = from !== null && from < 24 * 60 ? from : null;
    filters.to = to !== null && to > 0 ? to : null;
  }

  filters.weekendFilter = params.get('weekend') === 'filter';

  return { filters, lang: parseLang(params.get('lang')) };
}

/** The query string for `state`, keeping parameters this app doesn't own. Returns "" or "?…". */
export function serializeUrl(state: UrlState, currentSearch = ''): string {
  const params = new URLSearchParams(currentSearch);
  for (const name of OWN_PARAMS) params.delete(name);
  const f = state.filters;

  if (f.duration !== DEFAULT_FILTERS.duration) params.set('duration', String(f.duration));
  if (f.days !== DEFAULT_FILTERS.days) params.set('days', String(f.days));
  if (f.timesOfDay.length !== TIMES_OF_DAY.length) params.set('tod', f.timesOfDay.join(','));
  if (f.from !== null) params.set('from', toHhmm(f.from));
  if (f.to !== null) params.set('to', toHhmm(f.to));
  if (f.weekendFilter) params.set('weekend', 'filter');
  if (state.lang !== null) params.set('lang', state.lang);

  const query = params.toString().replace(/%2C/g, ',').replace(/%3A/g, ':');
  return query ? `?${query}` : '';
}

export function isTimeOfDay(value: string): value is TimeOfDay {
  return (TIMES_OF_DAY as readonly string[]).includes(value);
}
