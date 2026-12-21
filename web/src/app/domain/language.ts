/** Language resolution (AC-10.1, AC-10.3, AC-10.4, ADR-0006). */
import { Lang, parseLang } from './url-state';

export const LANG_STORAGE_KEY = 'courtfinder.lang';

/**
 * 1. `?lang=` if supported, 2. the remembered choice, 3. the browser: `pl…` → pl, any other known
 * language → en, 4. pl.
 */
export function resolveLang(urlLang: string | null, stored: string | null, browserLanguages: readonly string[]): Lang {
  const fromUrl = parseLang(urlLang);
  if (fromUrl) return fromUrl;
  const remembered = parseLang(stored);
  if (remembered) return remembered;
  const known = browserLanguages.filter((language) => language.trim() !== '');
  if (known.length === 0) return 'pl';
  return known[0].toLowerCase().startsWith('pl') ? 'pl' : 'en';
}

export function readStoredLang(): string | null {
  try {
    return localStorage.getItem(LANG_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function storeLang(lang: Lang): void {
  try {
    localStorage.setItem(LANG_STORAGE_KEY, lang);
  } catch {
    // storage unavailable (private mode, blocked): the URL still carries the language
  }
}
