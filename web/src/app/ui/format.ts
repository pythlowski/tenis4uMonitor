/** Locale-aware labels. Times are always 24-hour (AC-10.6); facility data is never translated. */
import { TIMEZONE, toHhmm } from '../domain/time';
import { Lang } from '../domain/url-state';

const LOCALE: Record<Lang, string> = { pl: 'pl-PL', en: 'en-GB' };

/** 90 → "1,5 h" (pl) / "1.5 h" (en); 30 → "30 min". */
export function durationLabel(minutes: number, lang: Lang): string {
  if (minutes < 60) return `${minutes} min`;
  return `${new Intl.NumberFormat(LOCALE[lang], { maximumFractionDigits: 1 }).format(minutes / 60)} h`;
}

/** "2026-12-05" → "sob. 5 gru" (pl) / "Sat 5 Dec" (en), UX-10. */
export function dayLabel(date: string, lang: Lang): string {
  const parts = new Intl.DateTimeFormat(LOCALE[lang], { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' })
    .formatToParts(new Date(`${date}T12:00:00Z`))
    .reduce<Record<string, string>>((acc, part) => ({ ...acc, [part.type]: part.value }), {});
  return `${parts['weekday']} ${parts['day']} ${parts['month']}`;
}

/** An ISO instant → "18:31" in Warsaw time. */
export function clockLabel(iso: string): string {
  return new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: TIMEZONE }).format(
    new Date(iso),
  );
}

export function rangeLabel(start: number, end: number): string {
  return `${toHhmm(start)}–${toHhmm(end)}`;
}
