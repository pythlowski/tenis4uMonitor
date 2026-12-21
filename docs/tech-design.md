---
status: approved
version: 1.0
date: 2026-12-21
branch: feat/web-app
links:
  prd: docs/prd.md (v1.4, approved)
  adr: docs/adr/ (ADR-0001 … ADR-0008, accepted)
---

# Tech design: Free Court Finder (web app)

This document describes **how** the MVP is built. The **why** of each major decision lives in the ADRs, which are referenced inline. Requirement ids (US-, AC-, FR-, BR-, NFR-, UX-) refer to the PRD.

## 1. Summary

One Docker Compose stack runs on the existing OCI VM:

- **`backend`** (Python 3.11, FastAPI, one uvicorn worker):
  - every 5 min, fetches all facilities in parallel through the existing providers;
  - converts free time into 30-min slots per court, with a `since` timestamp;
  - keeps them in memory and in JSON files;
  - after each cycle, sends Discord reports exactly as today;
  - serves one read-only endpoint, `GET /api/v1/availability`.
- **`web`** (nginx + Angular build):
  - serves the single-page app and proxies `/api`;
  - terminates HTTPS with Let's Encrypt certificates renewed by a **`certbot`** sidecar.
- **The browser** loads the data once and does all filtering (length, times of day, hour range, 7/14 days) and the window computation locally.

```
                         ┌──────────────────────── OCI VM (Docker Compose) ───────────────────────┐
 Browser (Angular SPA)   │  web: nginx :80/:443          backend: FastAPI/uvicorn :8000 (internal)│
 ──── HTTPS ───────────────▶  /        → static app                                                 │
                         │   /api/*   ──────────────────▶  GET /api/v1/availability ◀── SlotCache   │
                         │                                 GET /api/health              ▲  │        │
                         │  certbot (renew every 12 h)     FetchScheduler (every 5 min) │  │        │
                         │                                   ├─ fetch facilities ───────┘  │        │
                         │                                   │   (threads, parallel)       ▼        │
                         │                                   └─ post-cycle: DiscordStep   volume    │
                         │                                                      │         `state`  │
                         └──────────────────────────────────────────────────────┼──────────────────┘
                                   tenis4u API (via proxy pool)  twojtenis API   ▼ Discord webhooks
```

## 2. Repository layout

New and changed paths only. The flat `src/` import style stays (ADR-0001).

```
src/
  api/                      NEW  FastAPI app
    app.py                       create_app(), lifespan: load cache, start proxy pool + scheduler
    routes.py                    /api/v1/availability, /api/health
    schemas.py                   pydantic DTOs (the API contract, ADR-0004)
    export_openapi.py            writes openapi.json for the frontend type generation
  fetch_cycle.py            NEW  FetchCycle (one cycle) + FetchScheduler (async loop)
  slots.py                  NEW  intervals → 30-min slots, `since` assignment
  slot_cache.py             NEW  SlotCache (memory) + CacheRepository (JSON files)
  discord_step.py           NEW  post-cycle step: slots → windows → snapshot diff → dispatch
  availability.py           CHG  windows from slots (shared rules), Discord filters
  settings.py               CHG  discord.mode "off", state_dir, facility_timeout_seconds
  main.py                   CHG  runs uvicorn (one worker)
  monitor_service.py        DEL  split into fetch_cycle.py + discord_step.py
  providers/, http_client.py, proxy_background_service.py, notifications/   unchanged
tests/
  golden/*.json             NEW  shared window-rule cases (pytest + Vitest)
  test_slots.py, test_slot_cache.py, test_fetch_cycle.py, test_api.py, test_discord_step.py   NEW
web/                        NEW  Angular workspace (section 5)
deploy/                     NEW  docker-compose.yml, nginx/default.conf.template, README (server setup)
Dockerfile.backend          NEW
web/Dockerfile              NEW
.github/workflows/ci.yml    NEW  (replaces test.yml)  tests + build on PR and push
.github/workflows/deploy.yml CHG  tests → images → GHCR → SSH compose up
```

## 3. Backend

### 3.1 Time and timezone

- All facilities are in Poland. Providers return **naive local datetimes**, and the PRD reasons in local time.
- The backend works in `Europe/Warsaw` explicitly:
  - `TZ = ZoneInfo("Europe/Warsaw")`;
  - "now" is `datetime.now(TZ)`;
  - "today" is `datetime.now(TZ).date()`.
- Naive provider datetimes are interpreted as Warsaw local time.
- The container also sets `TZ=Europe/Warsaw` and installs `tzdata`, so logs show local time.
- Instants exposed in the API (`fetched_at`, `since`) are ISO 8601 with an offset.
- Slot times are `HH:MM` wall-clock strings on a given `date`.

### 3.2 Fetch cycle (ADR-0001, ADR-0003)

`FetchScheduler` is started in the FastAPI lifespan as an asyncio task. Its loop:

1. Run a cycle immediately at startup, then align to even boundaries of `fetch_interval_minutes` (XX:00, XX:05, …), as `MonitorService._seconds_until_next_slot` does today.
2. **Fetch:**
   - `FetchCycle.run()` fetches every configured facility **in parallel** with `asyncio.wait_for(asyncio.to_thread(provider.fetch_availability, facility, today, today + 13 days), facility_timeout_seconds)`.
   - The horizon is fixed at 14 days (NFR-07).
3. **Per facility, as soon as its fetch completes** (ADR-0003, option A):
   - Success: `slots.to_slots()`, then `slots.assign_since()`, then `SlotCache.put(entry)`, then `CacheRepository.save(entry)`.
   - Failure (exception or timeout): log with the traceback (`logger.exception`). The cache entry stays untouched, and nothing is exposed to users (AC-3.3).
4. **After all facilities have finished or timed out**, run the post-cycle steps in order (MVP: `DiscordStep`). A failing step is logged and does not affect the others.

Concurrency rules:
- Cache mutations happen **on the event loop thread**, after `await` returns. Request handlers read from the same thread, so no locks are needed.
- A timed-out thread cannot be killed; it keeps running in the background. `FetchCycle` remembers in-flight facilities and **skips** a facility in the next cycle if its previous fetch is still running (logged as a warning). This prevents piling up threads during a provider or proxy outage.
- The existing `HttpClient` retries (5 attempts, 10 s timeout, up to 30 s waiting for a proxy) can exceed 120 s in the worst case. That is acceptable: the timeout bounds the cycle, not the thread.
- The proxy pool (`ProxyBackgroundService`) is started at startup by creating the providers up front (`prepare_providers`, as today).

### 3.3 Slots and `since` (ADR-0004)

`slots.to_slots(courts: list[CourtAvailability]) -> dict[CourtKey, set[datetime]]` works as follows:
1. Group intervals by `court_id`, and merge overlapping or touching ones (`merge_intervals`).
2. For each merged span:
   - the first slot start is `ceil_to_half_hour(span.start)`;
   - a slot is added for each `t` while `t + 30 min <= span.end`.
   
   A slot is free only if all 30 min are free (BR-1).
3. A slot belongs to the date of its start. Slots before today are dropped.

`slots.assign_since(previous: CacheEntry | None, current: dict, fetched_at, horizon) -> dict[SlotKey, datetime | None]`:

| Case | `since` |
|---|---|
| No previous entry for the facility (first fetch ever) | `None` for every slot (baseline) |
| The slot existed in the previous entry | the previous `since` (kept) |
| The slot's date was **outside the previous entry's horizon**, e.g. the day that just entered the 14-day window at midnight | `None`. The day isn't "newly freed", it is just newly visible |
| Otherwise (the slot is new within an already-covered day) | `fetched_at` |

- A slot that was free, then booked, then freed again gets a new `since`, because it was missing from the previous entry.
- **Known risk:** if a provider ever returns an empty or partial response without raising an error, its slots vanish and later "reappear" with a fresh `since`. Discord has the same weakness today (snapshot diff). Phase 2 may add a sanity check, e.g. treat "zero courts returned" as a failed fetch.

### 3.4 Cache and persistence (ADR-0003)

```python
class CachedSlot(BaseModel):
    start: datetime            # aware, Europe/Warsaw
    since: datetime | None

class CachedCourt(BaseModel):
    court_id: str
    name: str
    slots: list[CachedSlot]

class CacheEntry(BaseModel):
    facility_id: str           # "provider:facility_id", e.g. "tenis4u:104"
    fetched_at: datetime
    horizon_from: date
    horizon_to: date
    courts: list[CachedCourt]
```

- `SlotCache` is a `dict[facility_id, CacheEntry]` kept in memory.
- `CacheRepository` stores each entry in `{state_dir}/cache/{facility.key}.json`, using the same pattern as `SnapshotRepository`.
  - Writes are atomic: write to a `.tmp` file, then `os.replace`.
  - An unreadable file is logged and ignored.
- At startup, all files are loaded before the first cycle, so the API immediately serves the last known data after a restart.

### 3.5 Discord step (ADR-0001, BR-6)

`DiscordStep.run(cache)` runs once per cycle, for every facility with a cache entry updated in this cycle:

1. **Windows:** `availability.windows_from_slots(court_slots, DiscordFilters)` computes the windows:
   - slots are limited to the configured `weekdays` and to `[begin_time, end_time]`;
   - each window is `duration_minutes / 30` consecutive slots on one court;
   - windows start every 30 min;
   - only dates within `days_ahead` are kept.
   
   The output is the same `FreeWindow(start, end, court_id, court_name)` model as today, so `snapshots/{key}.json` stays compatible.
2. **Diff and send:** `SnapshotsComparator.get_diff(old, new)`, then `SnapshotRepository.save(new)`, then `FacilityResult`, then `NotificationDispatcher.dispatch(results)`. This part is unchanged.
3. **Off switch:** with `discord.mode = "off"` the step is not registered.

`AvailabilityComputer` is replaced by `windows_from_slots`. The pure helpers (`merge_intervals`, `split_into_windows` semantics) move into `slots.py` / `availability.py` and are covered by the golden cases (§6).

### 3.6 API (ADR-0002, ADR-0004)

| Endpoint | Response |
|---|---|
| `GET /api/v1/availability` | `AvailabilityDto` (below). `Cache-Control: no-store` |
| `GET /api/health` | `{"status": "ok", "last_cycle_finished_at": "…" \| null}` |

```python
class SlotDto(BaseModel):
    start: str                    # "HH:MM"
    since: AwareDatetime | None

class CourtDto(BaseModel):
    name: str                     # "Badminton 4"
    short: str                    # "b4": short_court_name(name).lower(), as in Discord (BR-4)
    slots: list[SlotDto]          # sorted by start; only free slots

class DayDto(BaseModel):
    date: date
    courts: list[CourtDto]        # natural sort by name; courts without free slots omitted; [] = nothing free

class FacilityDto(BaseModel):
    id: str                       # "tenis4u:104"
    name: str
    booking_url: str
    fetched_at: AwareDatetime | None   # None → frontend shows "brak danych"
    days: list[DayDto]            # today … today+13, always 14 entries (empty when no data)

class AvailabilityDto(BaseModel):
    timezone: Literal["Europe/Warsaw"]
    slot_minutes: Literal[30]
    facilities: list[FacilityDto] # in config.toml order
```

- The response is built from `SlotCache` per request. This is cheap: about 5k slots, and it can be memoised per cache version if ever needed.
- Days are computed against **today**, so after midnight yesterday disappears even before the next cycle.
- No error or status fields (AC-3.3).
- OpenAPI: `python -m api.export_openapi > web/src/app/api/openapi.json`. The frontend generates `api-types.ts` from it with `openapi-typescript`, and CI fails if the committed types are out of date.
- In production nginx is the only entry point, so there is no CORS. In development the Angular dev server proxies `/api`.

### 3.7 Configuration

`config.toml` additions:

```toml
fetch_interval_minutes = 5          # existing
facility_timeout_seconds = 120      # NEW
state_dir = "state"                 # NEW: cache/, snapshots/ (and phase 2 SQLite) live here

[discord]
mode = "both"                       # "global" | "per_facility" | "both" | "off" (NEW)
```

- `Settings` validation of webhooks applies only when `mode != "off"`.
- `days_ahead`, `begin_time`, `end_time`, `duration_minutes` and `weekdays` remain **Discord-only** settings (BR-6).
- The web horizon is a constant of 14 days (NFR-07).
- Logs: the existing `Logger` writes rotating files to `{state_dir}/logs/` and also to stdout, so `docker compose logs backend` works.

## 4. Business rules in code

| Rule | Where |
|---|---|
| BR-1 slots, runs, 30-min step | `slots.py` (slotting), `availability.py` + `web/.../windows.ts` (runs) |
| BR-2 never combine courts | runs are computed per court |
| BR-3 hide started windows | browser: `window.start < now(Warsaw)`; Discord unchanged (future slots only) |
| BR-4 court abbreviations | backend `short` in the DTO |
| BR-5 time of day by start | `web/.../time-of-day.ts`: <12:00 morning, <17:00 midday, <21:00 afterwork, else evening |
| BR-6 Discord independent of web filters | `DiscordStep` uses only `config.toml` filters |

## 5. Frontend (ADR-0005, ADR-0006)

### 5.1 Stack

- Angular, the current stable major:
  - standalone components;
  - signals;
  - zoneless change detection;
  - `OnPush`.
- **Angular Material**, with an M3 theme. Components used:
  - `mat-button-toggle-group`: length, 7/14 days, PL/EN;
  - `mat-chip-listbox` / `mat-chip-option`: time-of-day legend and filter;
  - `mat-checkbox`: weekend option;
  - `mat-select`: hour range;
  - `mat-bottom-sheet`: chip details;
  - `mat-tooltip`: desktop hover;
  - `mat-progress-bar`: loading.
- **Transloco**, with `transloco-messageformat` and `transloco-locale`. Translations are bundled through an inline loader.
- Vitest for unit tests, Playwright for one end-to-end smoke test, npm.

### 5.2 Structure

```
web/src/app/
  api/
    openapi.json, api-types.ts           generated
    availability.client.ts               HttpClient GET /api/v1/availability
  domain/                                framework-free, pure TS (unit + golden tests)
    windows.ts                           slots → windows (runs, since, BR-1–3)
    time-of-day.ts                       BR-5
    view-model.ts                        windows → days → facility rows → chips
    url-state.ts                         parse/serialise filters (§5.4)
  state/
    filters.store.ts                     signals for every filter + URL sync
    availability.store.ts                data signal, loading/error, computed view model
    language.service.ts                  resolution order + switching (ADR-0006)
  ui/
    app-header/                          title + PL/EN toggle (UX-10)
    filter-panel/                        length, 7/14 days, hour range, weekend option
    tod-legend/                          coloured legend = time-of-day filter (UX-8)
    day-list/ → day-section/ → facility-row/ → slot-chip/
    chip-details-sheet/                  UX-3 bottom sheet
    empty-states/
  i18n/pl.json, en.json
  styles/tokens.css                      UX-8 palette, weekend backgrounds, light/dark
```

### 5.3 Data flow

```
URL ──parse──▶ FiltersStore (signals) ──┐
                                        ├─ computed ─▶ viewModel ─▶ templates
HTTP (once) ─▶ AvailabilityStore.data ──┘                 ▲
                                    now (signal, ticks every 60 s)
```

- `AvailabilityStore` calls the API **once**, on app start. There is no polling and no refresh button: F5 reloads (AC-3.2).
- `now` is a signal updated every 60 s, so windows that start while the page is open disappear (BR-3). This is not a data refresh.
- `viewModel = computed(() => buildViewModel(data(), filters(), now()))`. The computation is trivial for about 5k slots.

`windows.ts`, per facility → day → court:
1. Turn the slot starts into minutes since midnight.
2. Find runs of consecutive slots (difference = 30).
3. For each index `i` in a run where `n = duration / 30` slots follow, create a window `[start_i, start_i + duration)` with `since = max(non-null since of the n slots) ?? null`.
4. Filter the windows:
   - `start >= now`;
   - if the hour filters apply to this day (not a weekend while "weekend = all day"): the window fits within `from–to` (if set) **and** `timeOfDay(start)` is enabled.

`view-model.ts`:
- **Day** → facility rows. All facilities are shown, plus "brak wolnych" when a facility has no chips, "brak danych" when `fetched_at` is null, and "brak wolnych kortów" for a day with no chips at all (UX-5, AC-8.3).
- **Facility row** → chips grouped by `start`.
- **Chip** = `{start, end, timeOfDay, courts: [{short, name, since}]}`. The court count badge is shown when there are 2 or more courts (UX-9). Chips are sorted by start, with a visual gap between times of day (UX-8).
- **"+N"** (UX-4): chips have a fixed width. The row width, observed with a `ResizeObserver` signal, gives the number of chips that fit in 2 rows, and the rest collapse behind "+N".

### 5.4 URL state

Flat query parameters. Default values are **omitted**, so the default view has a clean URL.

| Param | Meaning | Values | Default |
|---|---|---|---|
| `duration` | window length, minutes | 30…240, step 30 | 60 |
| `days` | days shown | `7`, `14` | 7 |
| `tod` | enabled times of day | comma list: `morning`, `midday`, `afterwork`, `evening` | all |
| `from`, `to` | exact hour range | `HH:MM`, 30-min steps, `from < to` | none |
| `weekend` | hour filters also at weekends | `filter` | absent = whole day at weekends (AC-5.2a) |
| `lang` | UI language | `pl`, `en` | resolved (§5.5) |
| `f` | phase 2: facility list | comma list of `provider:facility_id` | configured facilities |

Rules:
- An invalid value resets only that parameter to its default (PRD §10). Unknown parameters are ignored and kept.
- If `from–to` is shorter than `duration`, the filter panel shows a validation hint, and that combination yields no windows.
- Every filter change writes the URL with `Location.replaceState`, which adds no history entry per click.
- The facility identity `provider:facility_id` equals `FacilityDto.id`, so phase 2 `f` links are purely additive.
- FR-11 (Could) uses the same serialised form in `localStorage`. The URL always wins.

### 5.5 Language (ADR-0006)

Resolution order:
1. `?lang=`;
2. `localStorage`, read and written inside try/catch;
3. `navigator.languages`: `pl*` gives `pl`, any other gives `en`;
4. `pl`.

A switch calls `setActiveLang`, updates `?lang=`, saves to `localStorage`, and sets `<html lang>` and `document.title`.

Formatting:
- dates use `Europe/Warsaw`;
- times are always `HH:mm` (24-hour);
- day headers: "sob. 6 gru" / "Sat 6 Dec";
- relative label: "dziś" / "today".

A Vitest test checks that `en.json` has every key from `pl.json`.

### 5.6 Look and feel

- Material M3 theme with neutral primary colours. The UX-8 time-of-day colours are CSS custom properties in `tokens.css`, defined for light and dark (`prefers-color-scheme`) and applied to the chips and the legend.
- Sticky day headers use `position: sticky` (UX-1). Weekend sections have their own background and a bold header.
- Mobile first from 360 px (NFR-01). At ≥ 1024 px, days flow into 2 columns (UX-7).
- States:
  - loading: progress bar + skeleton;
  - API unreachable: "Nie udało się załadować danych, odśwież stronę za chwilę";
  - no windows for the filters: message + hint (PRD §10).

## 6. Shared golden cases (ADR-0004)

`tests/golden/*.json` hold behavioural cases for the window rules shared by Python and TypeScript:

```json
{
  "name": "one court free 16:00-18:00, 60 min, gives three starts",
  "now": "2026-11-30T12:00",
  "date": "2026-11-30",
  "courts": [{ "short": "b4", "slots": [
    { "start": "16:00", "since": null }, { "start": "16:30", "since": null },
    { "start": "17:00", "since": "2026-11-30T11:20:00+01:00" }, { "start": "17:30", "since": null }]}],
  "filters": { "duration": 60, "from": null, "to": null },
  "expected": [
    { "court": "b4", "start": "16:00", "end": "17:00", "since": null },
    { "court": "b4", "start": "16:30", "end": "17:30", "since": "2026-11-30T11:20:00+01:00" },
    { "court": "b4", "start": "17:00", "end": "18:00", "since": "2026-11-30T11:20:00+01:00" }
  ]
}
```

- Cases cover:
  - runs and the 30-min step;
  - gaps;
  - two courts never combined;
  - `from–to` clipping;
  - started windows;
  - `since` = max ignoring null;
  - all-null `since`;
  - a duration longer than any run.
- Time-of-day and weekend rules are frontend-only. They are tested in Vitest only.
- pytest (`test_golden.py`) and Vitest (`windows.golden.spec.ts`) both load every file.

## 7. Testing

Tests describe behaviour: given data, the expected output.

| Area | Tests |
|---|---|
| Slots | intervals → slots (grid, merge, partial 30 min dropped), `since` table cases incl. first fetch and horizon rollover |
| Fetch cycle | one facility fails → its previous entry is kept and the others update; timeout → skipped next cycle while in flight; entries persisted and reloaded |
| API | `TestClient` with fake providers: shape, 14 days, empty days, `fetched_at = null`, no error fields, `no-store` header |
| Discord | the existing monitor/dispatcher/formatter tests, adapted to feed slots: the same messages for the same free time |
| Window rules | golden cases in both languages |
| Frontend | `url-state` (round trip, defaults omitted, invalid values), language resolution, view model (empty states, "+N"), translation key parity |
| End to end | Playwright against the built app with `/api` mocked by route interception: the page loads, shows chips, a length change updates the chips, the language switch works |

## 8. Build and deployment (ADR-0007)

### 8.1 Images

- **`Dockerfile.backend`:**
  - `python:3.11-slim` + `tzdata`, non-root user;
  - `pip install -r requirements.txt`;
  - copies `src/` and `config.toml`;
  - `ENV TZ=Europe/Warsaw PYTHONPATH=/app/src`;
  - `CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]`.
- **`web/Dockerfile`:**
  - multi-stage: `node:22` runs `npm ci && npm run build`;
  - then `nginx:alpine` with the `dist` folder and `nginx/default.conf.template`, where `server_name` comes from `${DOMAIN}` through the image's envsubst templates.

### 8.2 nginx

- **Port 80:**
  - `/.well-known/acme-challenge/` is served from the certbot webroot;
  - everything else redirects to HTTPS.
- **Port 443** with the Let's Encrypt certificate:
  - `/api/` → `proxy_pass http://backend:8000`;
  - `/` → `try_files $uri /index.html`;
  - cache headers: hashed assets `max-age=31536000, immutable`, `index.html` `no-cache`, `/api` `no-store` (also set by the backend);
  - gzip on;
  - basic security headers: `X-Content-Type-Options`, `Referrer-Policy` and a CSP allowing self.
- The container reloads nginx every 6 h, so renewed certificates are picked up.

### 8.3 Compose (`deploy/docker-compose.yml`)

```yaml
services:
  backend:
    image: ghcr.io/<owner>/courtfinder-backend:${TAG:-latest}
    env_file: .env
    volumes: [state:/app/state]
    restart: unless-stopped
  web:
    image: ghcr.io/<owner>/courtfinder-web:${TAG:-latest}
    environment: [DOMAIN=${DOMAIN}]
    ports: ["80:80", "443:443"]
    volumes: [certs:/etc/letsencrypt:ro, certbot-webroot:/var/www/certbot:ro]
    depends_on: [backend]
    restart: unless-stopped
  certbot:
    image: certbot/certbot
    volumes: [certs:/etc/letsencrypt, certbot-webroot:/var/www/certbot]
    entrypoint: sh -c 'trap exit TERM; while :; do certbot renew --webroot -w /var/www/certbot; sleep 12h & wait $${!}; done'
    restart: unless-stopped
volumes: { state: {}, certs: {}, certbot-webroot: {} }
```

### 8.4 Workflows

- **`ci.yml`** runs on pull requests and on push to `main`, and is reusable through `workflow_call`. It has three jobs:
  - `backend`: `pip install`, then `pytest`;
  - `frontend`: `npm ci`, `npm run lint`, `npm test` (incl. golden), `npm run build`, and a check that `api-types.ts` is up to date;
  - `e2e`: Playwright smoke.
- **`deploy.yml`** runs on push to `main`:
  1. `needs: ci`, so nothing ships when any test fails.
  2. Build and push both images to GHCR (`docker/build-push-action`, tags `<sha>` + `latest`, GHA layer cache).
  3. SSH to the VM:
     1. write `.env`;
     2. upload `docker-compose.yml`;
     3. no registry login is needed: the repository is **public**, and both GHCR packages are set to public visibility (§10);
     4. `TAG=<sha> docker compose pull && docker compose up -d`;
     5. `docker image prune -f`.
  4. GHCR cleanup (`actions/delete-package-versions`) keeps the last 5 versions of each image. Public packages have no storage or transfer limits, so this is housekeeping only.
- **Rollback:** `TAG=<previous sha> docker compose up -d` on the server.

Secrets:
- existing: `OCI_HOST`, `OCI_USERNAME`, `OCI_SSH_KEY`, and the `PROD_DISCORD__*` webhooks;
- new: `DOMAIN` (DuckDNS host name) and `CERTBOT_EMAIL`;
- phase 2: `VAPID_PRIVATE_KEY`.

### 8.5 One-time server setup and migration

Checked: the VM has 5.8 GiB RAM.

1. Create the DuckDNS subdomain and point it at the VM's public IP. The IP is static while the instance exists, so no updater is needed.
2. Open ingress 80/443 in the OCI security list **and** in the VM firewall. OCI Ubuntu images ship iptables REJECT rules.
3. Install Docker Engine + the compose plugin, and add the deploy user to the `docker` group.
4. Issue the first certificate: `docker compose run --rm -p 80:80 --entrypoint certbot certbot certonly --standalone -d $DOMAIN -m $CERTBOT_EMAIL --agree-tos`.
5. Copy the existing `~/tenis4uMonitor/snapshots/*.json` into the `state` volume under `snapshots/`, so Discord keeps its baseline and doesn't re-baseline.
6. `sudo systemctl disable --now tenis4uscript.service`. This must happen **before** the first `up`, so the old service and the new one never post to Discord at the same time.
7. Run the deploy workflow.
8. Verify:
   - `https://$DOMAIN/` shows chips;
   - `/api/health` returns `ok`;
   - `docker compose logs backend` shows a cycle every 5 min;
   - Discord still reports changes.

## 9. Phase 2 hooks (ADR-0008)

Not built in the MVP. The MVP already provides what phase 2 needs:
- `since` per slot;
- a post-cycle step list (push becomes a second step next to Discord);
- the shared window rules + golden cases;
- the `state` volume for SQLite;
- `provider:facility_id` ids and the URL query string format for stored filters.

## 10. Open items

| # | Item | Owner |
|---|---|---|
| 1 | DuckDNS subdomain name: deferred, needed only before the first deploy (§8.5 step 1) | owner |
| 2 | ~~Repository visibility~~ → checked 2026-12-21: `pythlowski/tenis4uMonitor` is **public**. GHCR packages for public images are free with no limits. After the first push, confirm that both packages (`courtfinder-backend`, `courtfinder-web`) are public in their package settings, so the server can pull without logging in. Images contain no secrets (those stay in `.env`) | owner, once |
| 3 | Check Transloco's support for the Angular major chosen at implementation time | dev, at scaffolding |
| 4 | Final UX-8 shades: verify contrast (WCAG AA) in both themes | dev, during UI work |

## 11. Follow-ups after the MVP (separate MRs)

- Convert `src/` into a `courtfinder.*` package and drop the `src`-on-path convention (ADR-0001).
- Move from `requirements.txt` to `pyproject.toml` + `uv` (ADR-0002).
- An ADR on Postgres (local container vs managed), only when a database is actually needed (ADR-0007).

## 12. Implementation notes (2026-12-21, M1–M6)

Places where the implementation differs from the sections above:

- **Logs** stay in `logs/` next to the working directory, not in `{state_dir}/logs/`. `Logger` already writes to stdout. The container will mount `logs/` as its own volume (M7).
- **Configuration precedence:** `config.toml` overrides environment variables, as it always did. To change `discord.mode` or `state_dir` locally, use a `config.dev.toml` rather than env vars.
- **Discord `duration_minutes`** must be a multiple of 30, which follows from the slot model.
- **Slot starts are naive Warsaw wall-clock datetimes** internally, like the providers' data. `fetched_at` and `since` are aware.
- **Frontend size:** ~136 kB gzipped initial bundle. That is Angular + Material: the overlays for select, tooltip and bottom sheet are the bulk. It is above the ADR-0005 estimate but well within NFR-02. The production budget is raised to 750 kB raw.
- **i18n:** no messageformat or transloco-locale; `Intl` is used instead (ADR-0006 implementation note).
- **Time-of-day legend:** plain toggle buttons (`aria-pressed`) styled as chips, not `mat-chip-option`, which fights Material's own selection model.
- **"Dane z HH:MM" and booking links** are shown once per facility in a status strip above the days. Each row still has its own "Rezerwuj ↗".
- **No ESLint yet:** type checking comes from `ng build`/`ng test` (strict TypeScript). Linting can be added with the CI work (M7).

