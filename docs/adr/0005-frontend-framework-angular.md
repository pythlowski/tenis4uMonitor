# ADR-0005: Frontend framework: Angular (standalone, signals, zoneless), static SPA

- Status: accepted
- Date: 2026-11-30
- Related: NFR-01, NFR-02, NFR-07, US-10, UX-1–UX-10, ADR-0002, ADR-0004, ADR-0006, ADR-0007, ADR-0008

## Context

The frontend does most of the product logic:
- it computes windows from 30-min slots (ADR-0004);
- it holds the filter state, synced to the URL (URL state, see the tech design);
- it renders sticky day headers, chips, expandable details and a legend that doubles as a filter;
- it switches language live (ADR-0006).

The page loads its data once, on page load. There is no polling and no auto-update (ADR-0003).

In phase 2 it needs a service worker for Web Push and a web app manifest, because iOS only delivers notifications to home-screen apps (ADR-0008).

The app is a single public page with no login. It is built to static files and served by nginx in the `web` container (ADR-0007).

## Decision drivers

- Fits the data flow "URL state → filters → computed windows → view".
- Fast enough on mid-range phones (NFR-02: results in ≤ 5 s).
- Builds to static files.
- TypeScript-first, with a test runner for the shared golden cases (ADR-0004).
- Room for a PWA and Web Push in phase 2.
- The owner wants to use and grow skills in the framework.

## Options considered

### A. Svelte 5 + Vite

- ✅ The smallest runtime (~15 kB) and the fewest concepts.
- ⚠️ Smaller ecosystem and job market.

### B. React + Vite

- ✅ The largest ecosystem and job market.
- ⚠️ Derived state needs `useMemo` and hook dependency discipline. ~45 kB runtime.

### C. Angular (chosen)

- ✅ Batteries included: HttpClient, the CLI, the test setup and a project structure.
- ✅ **Signals and `computed()`** fit "filters → windows" naturally: derived data recomputes by itself.
- ✅ `@angular/service-worker` / `SwPush` support Web Push in phase 2.
- ✅ Strong in the Polish job market, and the owner's preference.
- ⚠️ More concepts (DI, decorators) and more code per feature than A or B.
- ⚠️ ~50–70 kB gzipped. NFR-02 is still met easily.
- ⚠️ Built-in `@angular/localize` builds one bundle per language and cannot switch live (AC-10.2), so i18n is handled separately (ADR-0006).

### D. Vue 3 + Vite

- No strong reason over A, B or C.

## Decision

**Angular**, the current stable major at implementation time, as a static SPA:

- `ng new` with **no SSR**. The output goes to `web/dist`, and the `web` nginx image serves it (ADR-0007).
- **Standalone components** (no NgModules) and **signals** for all state (`signal`, `computed`, `effect`).
- **Zoneless change detection** (`provideZonelessChangeDetection`) and `OnPush` components. There are no zone.js costs, and updates are driven only by signals.
- **HttpClient** for the single `GET /api/v1/availability` call on page load. The result becomes a signal (`toSignal`). RxJS is used only where HttpClient requires it.
- **Same origin:**
  - in production, nginx serves the app and proxies `/api` (ADR-0007);
  - in development, `ng serve` proxies `/api` to uvicorn (`proxy.conf.json`).
- **TypeScript types** for the API are generated from OpenAPI with `openapi-typescript` (ADR-0002).
- Window logic lives in a framework-free `windows.ts` (plain functions, no Angular imports), so it is trivially testable against the golden cases.

### Supporting choices

1. **UI components: Angular Material** (the official library, released together with Angular).
   - It provides `mat-button-toggle` (length, 7/14 days, PL/EN), `mat-chip`, `mat-checkbox`, `mat-select` (hour range), `mat-tooltip` and `mat-bottom-sheet` (chip details, UX-3).
   - It is accessible and supports dark mode.
   - The UX-8 time-of-day palette is applied through Material theme tokens / CSS custom properties.
   - A small amount of own CSS covers what no library provides: sticky day headers (UX-1), weekend backgrounds and the 2-column desktop layout.
   - Rejected:
     - Tailwind: a utility CSS framework, not a component library, and the owner wants ready components;
     - PrimeNG: a history of breaking changes between majors;
     - spartan/ui: young.
2. **Tests:**
   - Vitest (the Angular CLI's unit test runner) for `windows.ts`, the golden cases, URL state and components;
   - one Playwright end-to-end smoke test: the page loads and shows chips.
3. **Package manager:** npm, with the lockfile committed.
4. **State:** plain signals in injectable services.
   - `FiltersStore` holds the filter signals and syncs them with the URL (URL state, see the tech design).
   - `AvailabilityStore` holds the API data as a signal plus `computed()` windows.
   - No NgRx: about 7 filter values and one request don't justify actions, reducers and effects. If the state grows, NgRx Signal Store is an easy upgrade.

## Consequences

- CI gains a Node job: `npm ci && npm run lint && npm test && npm run build`.
- Node is not needed on the server: the build is baked into the `web` image in CI (ADR-0007).
- i18n needs its own solution compatible with live switching (ADR-0006, revisit with Angular in mind).
- Phase 2 adds `@angular/service-worker` (manifest + `ngsw`) and `SwPush` for subscriptions.
