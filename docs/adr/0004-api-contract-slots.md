# ADR-0004: API contract: 30-min free slots per court with `since`, windows computed in the browser

- Status: accepted
- Date: 2026-11-30
- Related: NFR-07, BR-1–BR-5, AC-3.3, AC-3.4, UX-3, UX-9, PRD §14 "Later", ADR-0002, ADR-0003, ADR-0005, ADR-0008

## Context

NFR-07 says the backend returns complete data (14 days, whole day, all facilities), and the frontend does all the filtering:
- window length,
- times of day,
- hour range,
- number of days,
- and in phase 2, the facility list.

Changing a filter must not refetch (AC-3.4). The page loads data once, on page load (ADR-0003).

Future features (PRD §14 "Later") must work **without changing the DTO**:
- marking slots that became free recently (e.g. in the last hour);
- tapping a chip lists the courts and when each became available (extended UX-3).

Both supported providers work on a 30-minute grid. In the sample data all booking and opening times are on `:00` or `:30`.

## Decision drivers

- Changing a filter needs no new request.
- One simple definition of a window, shared by the browser and Discord (and push in phase 2).
- "Since when is this free" available per piece of free time.
- The contract reveals no error details (AC-3.3).
- A payload that is acceptable on mobile.

## Options considered

### Shape of free time

- **A. 30-minute slots per court, each with `since` (chosen)**
  - The slot is the smallest unit.
  - A window of length L is L/30 consecutive free slots on the same court.
  - A window's `since` is the latest `since` of its slots.
  - ✅ Trivial window logic in both languages, and trivial `since` tracking on the server.
- **B. Free intervals `{start, end, since}` per court**
  - ✅ More compact.
  - ❌ It needs interval merging and splitting in both languages, and segments split by different `since` values complicate the logic.
- **C. Precomputed windows for every length**
  - ❌ The payload is many times larger, and hour filtering is still needed in the browser.
- **D. The backend computes windows per request**
  - ❌ It violates NFR-07 and AC-3.4.

### Encoding of slots

- **A. A plain list of slot objects (chosen)**
  - Worst case, with everything free: ~32 slots × 14 days × ~6 courts ≈ 2.7k slots per facility.
  - That is ~130 kB of raw JSON, ~10–20 kB gzipped, because `since` values repeat.
  - We optimise only if measurements show a problem.
- **B. Runs of consecutive slots with the same `since` collapsed**
  - Smaller, but the frontend has to expand them back into slots. Deferred.

## Decision

Endpoints:

```
GET /api/v1/availability     MVP: the configured facilities
                             phase 2: ?f=tenis4u:104,twojtenis:958662f0-...  (URL state, see the tech design)
GET /api/health              liveness for monitoring
```

Response (indicative; the exact pydantic schema is in the tech design):

```jsonc
{
  "timezone": "Europe/Warsaw",
  "slot_minutes": 30,
  "facilities": [
    {
      "id": "tenis4u:104",
      "name": "Fame Sport Club",
      "booking_url": "https://app.tenis4u.pl/court/104",
      "fetched_at": "2026-11-30T18:31:40+01:00",       // null = never fetched → "brak danych"
      "days": [
        {
          "date": "2026-11-30",
          "courts": [
            {
              "name": "Badminton 4",
              "short": "b4",
              "slots": [
                { "start": "16:00", "since": null },
                { "start": "16:30", "since": null },
                { "start": "18:00", "since": "2026-11-30T18:20:11+01:00" }
              ]
            }
          ]
        }
      ]
    }
  ]
}
```

Rules:

- **Hierarchy:** facility → day → court → free slots. Only free slots are listed, sorted by `start`.
  - Days run for the full 14-day horizon. A day with no free slots has `courts: []`.
  - A court with no free slots that day is omitted.
- **Slot:**
  - `start` is local wall-clock time (`HH:MM`) in `Europe/Warsaw` on the day's `date`. The slot lasts `slot_minutes` (30).
  - A slot is listed only if the **whole** 30 minutes are free (BR-1).
  - A slot belongs to the day it starts on.
- **`since`** is the instant this slot was first seen free by the fetch cycle.
  - `null` means it was already free at the facility's first fetch (baseline), and it is treated as the oldest.
  - If a slot gets booked and later freed again, it gets a new `since`.
- **Window (browser and Python):**
  - Take L/30 consecutive slots on the same court.
  - Its starts are every slot from which L/30 consecutive slots follow, which gives the 30-min step of BR-1.
  - Courts are never combined (BR-2).
  - Its `since` is the max of its slots' `since`, ignoring `null`. If all are `null`, the result is `null`.
- **Filtering in the browser:**
  - Hour range and times of day: a window must fit the hour range, and its start time decides its time of day (BR-5).
  - Started windows are dropped (BR-3), with "now" taken from the browser clock in Warsaw time.
- **Courts:** `short` is computed on the server with the existing `short_court_name()` (BR-4). `name` is shown on tap or hover (UX-3, UX-9).
- **No status or error fields** (AC-3.3). `fetched_at` is the only freshness information.
- **Headers:** `Cache-Control: no-store`, so a reload (F5) always gets current data. nginx compresses the response (ADR-0007).
- **Evolution:** new optional fields may be added to any object, and clients ignore unknown fields. The API is versioned under `/api/v1`.

## Consequences

- **Server-side slot model:**
  - After each fetch, the provider's free intervals are cut into whole 30-min slots per court.
  - Each slot is compared with the facility's previous slot map `(court, date, start) → since`, which is kept in the cache entry and in `cache/{key}.json` (ADR-0003).
  - Existing slots keep their `since`. New ones get `since = fetched_at`.
  - On the very first fetch, all slots get `null`.
  - This is in the MVP, so history is already collected when the "recently freed" features ship.
- **Discord switches to the same slot model** for computing its windows.
  - Its `begin_time`/`end_time`/`duration_minutes`/`weekdays` filters still apply (BR-6).
  - Its "new windows" diff stays as it is today.
- **Window rules in two languages:** the browser has `windows.ts` and Python has `availability.py`. Shared behavioural test cases in `tests/golden/*.json` (slots + filters → expected windows with `since`) are run by both pytest and Vitest. Examples:
  - free 16:00–18:00, 60 min → starts 16:00, 16:30, 17:00;
  - two courts are never combined;
  - hour-range clipping;
  - started windows are dropped;
  - `since` = max of its slots.
- **Phase 2 (ADR-0008):** "slots with `since` after the previous cycle" is exactly the input push notifications need.
- **Future UX:** marking "new" uses the window's `since`, and the extended UX-3 lists each court with its window `since`. No contract change is needed.
