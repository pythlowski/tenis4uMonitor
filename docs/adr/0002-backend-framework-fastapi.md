# ADR-0002: Backend framework: FastAPI

- Status: accepted
- Date: 2026-11-30
- Related: ADR-0001, ADR-0003, ADR-0004, NFR-02, NFR-07

## Context

The API is small. In the MVP it has one read endpoint for schedules and a health check. In phase 2 it adds push subscription endpoints. The same process also runs the 5-min fetch cycle and Discord (ADR-0001).

The codebase is Python 3.11, already on pydantic v2 and pydantic-settings. The providers are synchronous (`requests`) and can be slow, because tenis4u goes through proxies with retries. So the server must not block other requests while a fetch cycle is running.

## Decision drivers

- Reuse pydantic models for response schemas and validation.
- Concurrency for a few slow outbound fetches, without rewriting the providers.
- Little boilerplate, typed endpoints and an auto-generated OpenAPI schema, which can feed the frontend's TypeScript types.
- Easy to test (in-process test client).

## Options considered

### A. FastAPI + uvicorn (recommended)

- ✅ Native pydantic v2: response models are the API contract (ADR-0004), and OpenAPI comes for free.
- ✅ Blocking provider calls run in a thread pool (`run_in_threadpool` / `asyncio.to_thread`), so the providers stay unchanged.
- ✅ Background tasks via the lifespan for the proxy pool and, in phase 2, the push checker.
- ✅ `TestClient` fits the existing pytest suite.
- ⚠️ New dependencies: `fastapi` and `uvicorn`. Both are mature and widely used.

### B. Flask

- ✅ Very simple and well known.
- ❌ No pydantic integration out of the box and no OpenAPI. Background work and concurrency need extra pieces.

### C. Litestar

- ✅ Similar to FastAPI, slightly faster, good pydantic support.
- ❌ Smaller community and fewer examples. The speed advantage doesn't matter at this traffic level.

### D. Standard library `http.server`

- ❌ Too much hand-written plumbing (routing, JSON, CORS, threading).

## Decision

**FastAPI served by uvicorn**, one worker process.

One worker is deliberate:
- the fetch cycle runs inside the process (ADR-0001), so several workers would mean several fetch loops and multiplied requests to the facilities (NFR-03);
- the schedule cache lives in memory (ADR-0003), so several workers would also mean several caches.

## Consequences

- `requirements.txt` gains `fastapi` and `uvicorn[standard]`. Their versions are pinned like the rest.
- Endpoints that touch providers must never call them directly on the event loop. Provider calls go through the cache service (ADR-0003), which runs them in threads.
- The frontend's TypeScript types are **generated** from the OpenAPI schema with `openapi-typescript` and committed. A contract change that the frontend doesn't handle fails `npm run check` in CI.
- If traffic ever needs more than one worker, the fetch cycle and the cache must move out of the request-serving processes. That would be a new ADR.
- Dependencies stay in `requirements.txt`, pinned.
- **Follow-up (separate MR, after the MVP, together with the `courtfinder.*` package from ADR-0001):** move to `pyproject.toml` + `uv`.
