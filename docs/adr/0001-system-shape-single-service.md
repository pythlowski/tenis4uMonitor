# ADR-0001: System shape: one service for the API, the fetch cycle and Discord

- Status: accepted
- Date: 2026-11-30
- Related: PRD §14 phases, FR-12, BR-6, NFR-03, ADR-0002, ADR-0003

## Context

The existing monitor (`src/main.py`, `MonitorService`) is a blocking loop. Every `fetch_interval_minutes` it fetches every facility and posts changes to Discord.

The web app needs an HTTP API backed by the same providers (tenis4u through the proxy pool, twojtenis directly), and that data also has to be fetched on a schedule.

Running two processes would mean two fetch loops and two proxy pools, so the facilities would get double the load. A refactor of the monitor is acceptable already in the MVP, as long as the Discord behaviour stays the same.

## Decision drivers

- One fetch loop: each facility is fetched once per cycle for both the website and Discord (NFR-03).
- Discord keeps working as today (BR-6).
- One maintainer means one process, one deploy and one proxy pool.
- A clean path to phase 2: push notifications plug into the same post-fetch hook, and Discord is removed later.

## Options considered

### A. Separate web service next to the unchanged monitor

- ✅ The monitor is untouched.
- ❌ Two fetch loops, two proxy pools and double the load on the facilities. The phase-2 merge would happen anyway.

### B. One service: FastAPI with the fetch cycle and Discord inside (chosen)

- ✅ One fetch per facility per cycle, shared by the website and Discord.
- ✅ One deploy and one systemd unit.
- ⚠️ A restart or crash stops the website and Discord together. That is accepted at this scale.

### C. Separate repository for the web app

- ❌ The providers would have to be copied or published as a package.

## Decision

**Option B.**

The single service (`courtfinder`) is a FastAPI application served by uvicorn (ADR-0002) and works as follows:

1. **Fetch cycle:**
   - Every `fetch_interval_minutes` (5, as today), regardless of website traffic, it fetches each facility for the full horizon (14 days, whole day).
   - Viewers never trigger fetches (details in ADR-0003).
   - The first cycle runs right after startup.
   - Later cycles align to even boundaries, as today.
2. **Concurrency:**
   - The cycle is an asyncio task started in the FastAPI lifespan.
   - Blocking calls run in threads via `asyncio.to_thread`: provider fetches, Discord webhooks and snapshot I/O.
   - The provider classes are unchanged.
3. **Shared data:**
   - Each fetch stores the facility's free 30-min slots per court in an in-memory cache (ADR-0003, ADR-0004). The API serves from that cache.
4. **Discord after each cycle:**
   - After each cycle, the Discord step computes windows from the same data using its own filters from `config.toml` (`begin_time`, `end_time`, `duration_minutes`, `weekdays`; BR-6).
   - It diffs them against `snapshots/{key}.json` and sends messages exactly as today.
   - The snapshot format does not change.
5. **Configuration:**
   - New `discord.mode = "off"` value: no webhooks are required, so the service runs locally or in tests without Discord.
   - The web service and Discord read the same `config.toml` facility list.

## Consequences

- `MonitorService` is split into:
  - a fetch step (providers → cache),
  - a Discord step (cache → windows → diff → dispatch),
  - a scheduler that runs both every cycle.
  
  The existing `run_once` tests are adapted to the new structure and keep testing the behaviour: which messages are sent for which data.
- `availability.py` keeps the window logic. Hour clipping becomes a Discord-only filter applied to the cached whole-day data.
- Deployment:
  - The new systemd unit `courtfinder.service` replaces `tenis4uscript.service`.
  - The production checklist must disable the old unit before enabling the new one, so the two never post to Discord at the same time.
  - `snapshots/` stays where it is, so the switch does not trigger a new baseline.
- The code layout stays flat (`from providers import ...` with `src` on the path). The new API code goes to `src/api/`.
- **Follow-up (separate MR, after the MVP):**
  - Convert `src/` into a proper package (`courtfinder.*`) with relative or absolute package imports.
  - Remove the `src`-on-path convention.
  - Update the entry points and the systemd unit.
- Phase 2: the push checker (ADR-0008) runs as another post-cycle step next to Discord. Retiring Discord means removing that step.
