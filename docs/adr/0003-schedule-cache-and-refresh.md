# ADR-0003: Schedule cache: fixed 5-min cycle, in memory + JSON files, per-facility fetch time

- Status: accepted
- Date: 2026-11-30
- Related: US-3 (AC-3.1–3.3), NFR-02, NFR-03, NFR-04, NFR-07, ADR-0001, ADR-0002, ADR-0004

## Context

ADR-0001 fixed the fetch model: one service fetches every facility every 5 min, regardless of page visits, and the page never triggers a fetch. PRD v1.2 sets these requirements:
- data is no older than 5 min (AC-3.1);
- no refresh button and no automatic update of an open page: the user reloads the page (AC-3.2);
- each facility shows only its own last successful fetch time;
- the last known data is shown when a fetch fails, with no error details for users, which go to the logs only (AC-3.3).

Fetch times vary a lot:
- tenis4u goes through free proxies with up to 5 retries, so a fetch can take from under a second to tens of seconds;
- twojtenis needs 2 booking requests for 14 days.

## Decision drivers

- Requests are served instantly from memory (NFR-02).
- A slow or failing facility doesn't delay or hide the others (NFR-04).
- A restart or deploy doesn't erase the last known data.
- No new dependencies or infrastructure for one small entry per facility.

## Options considered

### Storage for surviving restarts

- **A. Plain JSON files, one per facility, via a pydantic model (chosen)**
  - This is the same pattern as `SnapshotRepository` / `FacilitySnapshot` today.
  - ✅ No dependency. Readable and debuggable by hand on the server. Validated on load.
- **B. Python caching mechanisms**
  - `functools.lru_cache` / `functools.cache`: memoise function results in memory. They have no persistence and no expiry, and they cache a call rather than state written by a background loop. ❌ They don't fit.
  - `cachetools.TTLCache`: in memory with expiry. ❌ Expiry is not wanted, because the last known data must stay until replaced, and it doesn't survive restarts.
  - `shelve` / `pickle`: persistent. ❌ Pickle is tied to class definitions, so a refactor can make old files unreadable. It is also not human-readable.
  - `diskcache` (third party, SQLite-backed): persistent with TTL. ❌ A dependency for what is effectively 2 small JSON documents overwritten every 5 min.
- **C. Memory only**
  - ❌ The page is empty after every restart until the first fetch.

### Fetching within a cycle

- **A. Facilities in parallel (one thread each), timeout per facility (chosen)**
  - ✅ A slow tenis4u doesn't delay twojtenis.
- **B. Sequential, as today**
  - ❌ One slow facility delays all the others.

### When fetched data becomes visible to the API

Facility A finishes at 18:35:05 while facility B is still being fetched.

- **A. Per facility, immediately (chosen)**
  - A request at 18:35:10 returns A's new data (`fetched_at` 18:35:05) and B's previous data (`fetched_at` 18:30:12).
  - Each facility's data is internally consistent, because the entry is replaced as a whole, never partially, and its time shows exactly how fresh it is.
- **B. Whole cycle at once**
  - Fetched data is held until all facilities finish (or time out), then all entries are swapped together.
  - ✅ All facilities change at the same moment.
  - ❌ A's fresh data waits for the slowest facility, up to the 120 s timeout. The per-facility times would still differ anyway.

## Decision

1. **Cache entry per facility**, keyed by `provider:facility_id` (URL state, see the tech design), holding:
   - the free 30-min slots with their `since`, for 14 days, whole day, per court (ADR-0004);
   - `fetched_at`, the last successful fetch.
   
   A failed fetch keeps the previous entry unchanged and is **logged** with the error. Nothing about the error is exposed in the API.
2. **Cycle:**
   - Every 5 min, facilities are fetched in parallel threads, each with a timeout of 120 s.
   - When all have finished, the post-cycle steps run: Discord (ADR-0001), and push in phase 2 (ADR-0008).
3. **Visibility:** each facility's entry is replaced as a whole as soon as its fetch succeeds (option A above).
4. **Persistence:**
   - In memory, the cache is a plain dict.
   - After each successful fetch, the entry is written to `cache/{key}.json` through a pydantic model, atomically (temp file + rename).
   - At startup, the files are loaded before the first cycle.
5. **API per facility:**
   - `fetched_at` is a timestamp, or `null` if the facility was never fetched successfully. In that case the page shows "brak danych" (no data).
   - There is no status field and no error field.
6. **No auto-update:** the page loads data once, on page load. Newer data needs a reload (F5).

Parameters, in config with defaults:

| Name | Default |
|---|---|
| `fetch_interval_minutes` | 5 |
| `horizon_days` | 14 |
| `facility_timeout_seconds` | 120 |

## Consequences

- The facility systems see as much traffic as today: one fetch per facility per 5 min, regardless of viewers (NFR-03).
- `cache/` joins `snapshots/` as git-ignored runtime state on the server.
- A page left open shows ageing data. The per-facility "dane z HH:MM" makes that visible.
- Errors are visible only in the server logs. Alerting on long failures is out of scope.
