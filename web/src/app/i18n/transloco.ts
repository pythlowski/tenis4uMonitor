import { Injectable, isDevMode } from '@angular/core';
import { Translation, TranslocoLoader, provideTransloco } from '@jsverse/transloco';
import { of } from 'rxjs';

import en from './en.json';
import pl from './pl.json';

/** Plural forms are picked with Intl.PluralRules (see pluralKey); both languages are bundled: a few kB, no extra request and no flash of untranslated text (ADR-0006). */
export const TRANSLATIONS: Record<string, Translation> = { pl, en };

@Injectable({ providedIn: 'root' })
export class InlineLoader implements TranslocoLoader {
  getTranslation(lang: string) {
    return of(TRANSLATIONS[lang] ?? pl);
  }
}

export function provideI18n() {
  return [
    provideTransloco({
      config: {
        availableLangs: ['pl', 'en'],
        defaultLang: 'pl',
        fallbackLang: 'pl',
        missingHandler: { useFallbackTranslation: true, logMissingKey: isDevMode() },
        reRenderOnLangChange: true,
        prodMode: !isDevMode(),
      },
      loader: InlineLoader,
    }),
  ];
}

/** "chip.courts" + 3 → "chip.courts.few" in Polish, "chip.courts.other" in English. */
export function pluralKey(key: string, count: number, lang: string): string {
  return `${key}.${new Intl.PluralRules(lang).select(count)}`;
}
