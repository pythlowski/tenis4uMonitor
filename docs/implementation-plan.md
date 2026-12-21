---
status: active
date: 2026-12-21
branch: feat/web-app
links:
  prd: docs/prd.md
  tech-design: docs/tech-design.md
  adr: docs/adr/
---

# Implementation plan: Free Court Finder MVP

Tick a box when its task is merged into `feat/web-app` with green tests. Section numbers (§) refer to `docs/tech-design.md`.

Each milestone ends in a working, testable state. Estimates are focused working time for one developer.

| # | Milestone | Result you can see | Estimate |
|---|---|---|---|
| M1 | Slots and `since` | `pytest` green on slot logic and golden cases | 4–6 h |
| M2 | Fetch cycle + Discord step | the service posts to Discord as today, now from slots | 4–6 h |
| M3 | API | `curl localhost:8000/api/v1/availability` returns real data | 3–4 h |
| M4 | Frontend scaffold | `npm start` shows an empty Angular page with live API data in the console | 2–3 h |
| M5 | Frontend domain logic | Vitest green: windows, golden cases, URL state, language | 4–6 h |
| M6 | Frontend UI | the full page works locally in PL and EN | 10–14 h |
| M7 | Containers + CI/CD | `docker compose up` works locally; CI green on a PR | 4–6 h |
| M8 | Production rollout | `https://<domain>/` live; Discord still reporting | 2–3 h |

## M1. Slots and `since` (§3.1, §3.3, §6)

- [x] `settings.py`: `discord.mode = "off"` (skips webhook validation), `state_dir`, `facility_timeout_seconds`. Tests in `test_settings.py`.
- [x] Timezone helpers in one place: `TZ = ZoneInfo("Europe/Warsaw")`, `now()`, `today()`. Naive provider datetimes are treated as Warsaw time.
- [x] `slots.to_slots()`: merge per court, cut into whole 30-min slots on the :00/:30 grid, drop slots before today. Tests in `test_slots.py`.
- [x] `slots.assign_since()`: the four cases in the §3.3 table (first fetch, kept, horizon rollover, newly freed). Tests in `test_slots.py`.
- [x] Golden case format + about 8 cases in `tests/golden/` (§6 list), with a pytest runner in `test_golden.py`.
- [x] `availability.windows_from_slots()`: shared run logic + `from–to` clipping + `since` = max ignoring null. It must pass the golden cases.

## M2. Fetch cycle + Discord step (§3.2, §3.4, §3.5)

- [x] `slot_cache.py`: `CacheEntry` models, `SlotCache` (dict), `CacheRepository` (atomic JSON write, load all at startup, ignore unreadable files). Tests in `test_slot_cache.py`.
- [x] `fetch_cycle.FetchCycle`:
  - facilities fetched in parallel (`to_thread` + `wait_for`);
  - each cache entry updated as soon as its facility finishes;
  - on failure, the old entry is kept and the error is logged;
  - an in-flight facility is skipped in the next cycle;
  - post-cycle steps run after all facilities finish.
  
  Tests in `test_fetch_cycle.py` with fake providers.
- [x] `discord_step.DiscordStep`: slots → `windows_from_slots` with the Discord filters → `SnapshotsComparator` → `NotificationDispatcher`. Port the behaviour tests from `test_monitor_service.py`: same free time, same messages.
- [x] `FetchScheduler`: first cycle at startup, then aligned to `fetch_interval_minutes` boundaries.
- [x] Remove `monitor_service.py` and its tests once the ported tests are green.

## M3. API (§3.6, §3.7)

- [x] `api/schemas.py`: the DTOs from §3.6.
- [x] `api/routes.py`:
  - `GET /api/v1/availability` builds the response from the cache: 14 days from today, natural court order, `short` lower-cased, `Cache-Control: no-store`;
  - `GET /api/health`.
- [x] `api/app.py` lifespan: load the cache from disk, create providers (proxy pool), start `FetchScheduler`, stop it on shutdown.
- [x] `test_api.py` with `TestClient` + fake providers: shape, empty days, `fetched_at = null`, no error fields, header.
- [x] `api/export_openapi.py`, which writes `web/src/app/api/openapi.json`.
- [x] `main.py` runs uvicorn with one worker. The logger already writes to stdout; log files stay in `logs/` (the container mounts it as a volume).
- [x] `requirements.txt`: add pinned `fastapi` and `uvicorn[standard]`.
- [x] Manual check: `python src/main.py`, then `curl localhost:8000/api/v1/availability` shows both facilities after the first cycle.

## M4. Frontend scaffold (§5.1, §5.2)

- [x] `ng new web`: standalone, no SSR, zoneless, strict TypeScript.
- [x] Add Angular Material (M3 theme), Transloco, and Vitest. (Angular 22.3; messageformat and transloco-locale dropped: `Intl.PluralRules` / `Intl.DateTimeFormat` cover the few plurals and dates and save ~18 kB.)
- [x] `proxy.conf.json`: `/api` → `localhost:8000`.
- [x] `npm run api:types`: `openapi-typescript` → `api-types.ts`, plus a `api:check` script that fails when the types are outdated.
- [x] `AvailabilityStore` with Angular's `httpResource` (load once, then `loading` / `error` / `data` signals); no separate client class needed.
- [x] Manual check: `npm start` with the backend running; the data is visible in Angular DevTools or the console.

## M5. Frontend domain logic (§4, §5.3–5.5)

- [x] `domain/windows.ts`: runs, `since`, `from–to`, BR-3. A Vitest runner over `tests/golden/*.json`.
- [x] `domain/time-of-day.ts`: BR-5 boundaries. Unit tests on the boundaries (11:30, 12:00, 16:30, 17:00, 20:30, 21:00).
- [x] Weekend rule: hour filters skipped on Saturday and Sunday unless `weekend=filter`. Unit tests.
- [x] `domain/url-state.ts`: parse/serialise per §5.4 (defaults omitted, invalid values reset one by one, unknown parameters kept). Unit tests.
- [x] `FiltersStore`: signals seeded from the URL, an effect that writes `Location.replaceState`.
- [x] `domain/view-model.ts`:
  - days → facility rows → chips with courts;
  - "brak wolnych", "brak danych" and "brak wolnych kortów".
  
  Unit tests.
- [x] `LanguageService`: resolution order (URL → `localStorage` → `navigator.languages` → `pl`), switching side effects. Unit tests.
- [x] `now` signal ticking every 60 s, wired into the view model.

## M6. Frontend UI (§5.6, PRD §11)

- [x] `styles/tokens.css`: the UX-8 palette for light and dark, weekend backgrounds, Material theme hookup.
- [x] `app-header`: title + PL/EN `mat-button-toggle` (UX-10).
- [x] `filter-panel`: length (30 min–4 h), 7/14 days, hour range `mat-select`s with validation, weekend checkbox.
- [x] `tod-legend`: coloured chips that toggle times of day (AC-5.2, UX-8).
- [x] `day-list` / `day-section`: sticky headers, the "dziś" label, weekend styling, the empty-day line (UX-1, UX-5).
- [x] `facility-row` + `slot-chip`: time-of-day colours and gaps, court count badge (UX-9), "Rezerwuj ↗" link, "dane z HH:MM" (AC-3.3).
- [x] "+N" collapse after 2 rows via a `ResizeObserver` (UX-4).
- [x] `chip-details-sheet`: `17:00–18:00 · wolne: b4, b5` + booking button (UX-3); `mat-tooltip` on desktop.
- [x] Loading, API-unreachable and no-results states with the hint (PRD §10).
- [x] `pl.json` / `en.json` for all strings (incl. the Material aria labels in use), plurals, day headers. A key-parity Vitest test.
- [x] Two-column layout from 1024 px (UX-7). Check at 360 px width (NFR-01).
- [x] Playwright smoke test (mocked `/api`): load → chips visible → change length → chips change → switch to EN → labels change.
- [x] Manual pass against PRD acceptance criteria US-1, 2, 3, 4, 5, 8, 10.

## M7. Containers + CI/CD (§8.1–8.4)

- [ ] `Dockerfile.backend` (slim, `tzdata`, non-root, `TZ`, `PYTHONPATH`, uvicorn command).
- [ ] `web/Dockerfile` (node build → `nginx:alpine`) + `nginx/default.conf.template` (§8.2).
- [ ] `deploy/docker-compose.yml` (§8.3) + a local override without TLS for testing.
- [ ] Manual check: `docker compose up` locally, then the page works at `http://localhost`.
- [ ] `.github/workflows/ci.yml` (backend, frontend incl. `api:check`, e2e). Delete `test.yml`.
- [ ] `.github/workflows/deploy.yml`: `needs: ci`, then build and push to GHCR, then SSH (`.env`, compose file, `pull`, `up -d`, `prune`), then GHCR cleanup (keep 5).
- [ ] Add the GitHub secrets `DOMAIN` and `CERTBOT_EMAIL`.

## M8. Production rollout (§8.5)

- [ ] Pick the DuckDNS subdomain and point it at the VM's IP.
- [ ] Open 80/443 in the OCI security list and the VM's iptables.
- [ ] Install Docker Engine + the compose plugin on the VM.
- [ ] Issue the first certificate (certbot standalone).
- [ ] Copy `~/tenis4uMonitor/snapshots/*.json` into the `state` volume.
- [ ] `sudo systemctl disable --now tenis4uscript.service`.
- [ ] Merge to `main`, which runs the deploy workflow.
- [ ] Set both GHCR packages to public if they aren't already.
- [ ] Verify: the page over HTTPS, `/api/health`, a cycle every 5 min in the logs, Discord reports on the next change.
- [ ] Update `README.md`: what the project is now, local development (backend + `ng serve`), Docker, configuration.

## After the MVP (separate MRs)

- [ ] Convert `src/` into a `courtfinder.*` package (ADR-0001).
- [ ] Move to `pyproject.toml` + `uv` (ADR-0002).
- [ ] FR-11: remember settings on the device (Could).
- [ ] Phase 2: custom facility list `f` (US-6) and Web Push (ADR-0008), then retire Discord.
