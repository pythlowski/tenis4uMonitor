# ADR-0006: i18n: runtime translations in Angular

- Status: accepted
- Date: 2026-11-30
- Related: US-10 (AC-10.1–10.6), FR-14, NFR-05, UX-10, ADR-0005, ADR-0008

## Context

The UI is in Polish (default) and English.

**Language selection:**
- the language is detected from the browser, can be set with `?lang=` and is remembered on the device;
- **the switch is live**: no reload, no data refetch, no lost filters (AC-10.2).

**What is translated:**
- day and month names and relative dates ("dziś" / "today") follow the language;
- facility and court data is not translated;
- a missing translation falls back to Polish;
- adding a language must need only a new set of translations (NFR-05).

The UI has roughly 40–60 strings. A few have plurals: "+3 nowe terminy" needs Polish's three plural forms. A few have interpolation: "dane z 18:31".

The frontend is Angular with signals, zoneless (ADR-0005).

## Decision drivers

- Live switching without a reload (AC-10.2).
- Correct Polish plurals and date formats.
- A missing key is noticed: at build time, or at least it falls back to Polish, never an empty label.
- A standard, documented approach rather than hand-rolled infrastructure. The owner prefers ready-made libraries.

## Options considered

### A. `@angular/localize` (built-in)

- ✅ Official, and translations are compiled in, so there is zero runtime cost.
- ❌ It builds **one app per language** (`/pl/`, `/en/`). Switching means navigating to the other build, which reloads the page and the data. That violates AC-10.2.

### B. Transloco (`@jsverse/transloco`) (chosen)

- ✅ The de facto standard for runtime i18n in Angular. Live switching via `setActiveLang()`, and it works with standalone components and signals (`translateSignal`).
- ✅ Translations in JSON files per language (`pl.json`, `en.json`), so a new language means a new file plus one config entry (NFR-05).
- ✅ Fallback language (`pl`) for missing keys, configurable `missingHandler`.
- ✅ Plurals through the MessageFormat plugin (ICU syntax: `{count, plural, one {...} few {...} many {...}}`).
- ✅ `@jsverse/transloco-locale` provides date pipes that follow the active language.
- ⚠️ Keys are strings, so a typo is caught at runtime, not at build. Mitigation: a unit test that checks `en.json` has no keys missing from `pl.json`, plus Transloco's key-extraction tooling (optional).

### C. ngx-translate

- ✅ Older and very widespread, live switching.
- ⚠️ Plurals and locale formatting need extra plugins. Transloco covers the same ground with better standalone and signals support.

### D. Own typed dictionaries + `Intl`

- ✅ Zero dependencies and compile-time key checking.
- ⚠️ Hand-rolled infrastructure, against the owner's preference for ready-made libraries.

## Decision

**Transloco**, with:
- `transloco-messageformat` for plurals;
- `transloco-locale` for date formatting.

Language resolution, in order (AC-10.1, AC-10.3, AC-10.4):
1. `?lang=` if supported;
2. the language remembered in `localStorage` (try/catch: skipped if storage is unavailable);
3. `navigator.languages`: the first entry starting with `pl` gives `pl`; any other determinable language gives `en`;
4. otherwise `pl`.

On a language change:
- `setActiveLang()`;
- `?lang=` written to the URL;
- the choice saved to `localStorage`;
- `document.documentElement.lang` and `document.title` updated (AC-10.5).

Formatting rules:
- Dates and times use the `Europe/Warsaw` timezone.
- Times are always 24-hour (`HH:mm`) in both languages (AC-10.6).
- Day headers follow UX-10: "sob. 6 gru" / "Sat 6 Dec".

Loading and coverage:
- **Translations are bundled** into the app with an inline loader (static imports of `pl.json` and `en.json`). There is no extra request at startup and no flash of untranslated text. Both files together are a few kB. Lazy HTTP loading can be switched on later if the number of languages grows.
- **Angular Material's own strings** that are actually displayed or announced (e.g. aria labels of the bottom sheet, button toggles or select) are provided through Transloco. Unused Material texts stay as they are.

## Consequences

- New dependencies: `@jsverse/transloco`, `@jsverse/transloco-messageformat`, `@jsverse/transloco-locale`.
- Translation files live in the repository. A test checks key parity between languages.
- Phase 2 (ADR-0008): push notification texts are rendered on the server. The subscription stores `lang`, and the backend keeps a small Python dictionary for the 3–5 notification strings. They are deliberately not shared with the frontend files.
- Facility and court names pass through untouched.

## Implementation note (2026-12-21)

Transloco is used as decided. Its two plugins were dropped during implementation, because the UI needs only one plural string and a few date formats:
- `transloco-messageformat` added ~18 kB gzipped and a CommonJS dependency;
- plural forms are now picked with `Intl.PluralRules` (keys `chip.courts.one|few|many|other`);
- dates use `Intl.DateTimeFormat` directly (`web/src/app/ui/format.ts`).

Interpolation uses Transloco's default `{{param}}` syntax. If many plural or ICU strings appear later (e.g. phase 2 notification texts in the UI), re-adding `transloco-messageformat` is a drop-in change.

