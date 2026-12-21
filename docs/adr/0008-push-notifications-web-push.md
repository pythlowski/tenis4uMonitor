# ADR-0008: Notifications: self-hosted Web Push (VAPID) + SQLite

- Status: accepted
- Date: 2026-11-30
- Phase: 2. Nothing is built in the MVP. ADR-0001, ADR-0003 and ADR-0004 and the URL state (tech design) are already shaped for it.
- Related: US-9 (AC-9.1–9.5), FR-13, NFR-05, NFR-06, PRD §14 "Browser notifications", ADR-0005, ADR-0006, ADR-0007

## Context

Phase 2 replaces Discord with browser notifications.

**Requirements:**
- no accounts, one subscription per device;
- filters equal to the page view: facilities, hours, length (the same URL query string);
- notifications only for **new** slots: a window appeared or grew;
- at most 1 notification per 15 min per device, with the rest batched ("+3 nowe terminy");
- the text in the subscriber's language;
- no personal data stored (NFR-06).

**On iOS**, notifications work only for sites added to the home screen, so a web app manifest and a service worker are needed.

**What already exists after the MVP:**
- a post-cycle hook in the single service (ADR-0001);
- 30-min slots with `since` (ADR-0004);
- an Angular frontend (ADR-0005);
- a Docker `state` volume (ADR-0007).

## Decision drivers

- Privacy: no third party receives filters or device identifiers beyond the browser's own push service.
- No vendor account or SDK lock-in, zero cost.
- Reuse what the MVP builds: the post-cycle hook, `since`, the shared window rules and the golden cases.
- Simple persistence that survives deploys.

## Options considered

### Delivery

- **A. Standard Web Push with VAPID keys, sent by the backend with `pywebpush` (chosen)**
  - ✅ An open standard in all modern browsers. Payloads are encrypted end to end, and the browser vendor's push service (FCM, Mozilla, Apple) only relays them.
  - ✅ The subscription endpoint is the only identifier (NFR-06).
  - ⚠️ We handle expired subscriptions ourselves: delete them on HTTP 404/410.
- **B. OneSignal / Firebase Cloud Messaging SDK**
  - ❌ A third-party SDK and account, tracking concerns (NFR-06) and lock-in.
- **C. ntfy.sh / Telegram bot / email**
  - ❌ A separate app or account; doesn't fit "enable on this page".

### Storage

- **A. SQLite file in the `state` volume (chosen)**
  - ✅ Standard library, no extra service, no extra RAM, backed up with the volume.
  - ✅ Small data: one row per device.
- **B. Postgres (local container or external managed)**
  - ✅ Ready for growth.
  - ❌ An extra service or an external dependency for a few hundred rows at most.
  - The data layer reads `DATABASE_URL`, so a later switch doesn't change this design (ADR-0007).

### Service worker

- **A. Angular's `@angular/service-worker` (`ngsw`) + `SwPush` (chosen)**
  - ✅ Built in, and it handles showing the notification and opening the URL on click (`onActionClick: navigateLastFocusedOrOpen`) from the payload alone.
  - ⚠️ `ngsw` also caches the app shell. It must be configured so `/api` is never cached (F5 = current data, ADR-0003).
- **B. A hand-written service worker**
  - ✅ Full control.
  - ❌ More code for the same result.

## Decision

**Web Push with VAPID + `pywebpush`, SQLite in the `state` volume, Angular `ngsw` + `SwPush`.**

- **Frontend:**
  - Web app manifest + `ngsw`.
  - "Włącz powiadomienia" (enable notifications) calls `SwPush.requestSubscription` with the VAPID public key.
  - It POSTs the subscription with the current URL query string (filters, `f`, `lang`).
  - The subscription id is kept in `localStorage`, so the same device can change or remove it (AC-9.3).
  - A short iOS hint, "dodaj do ekranu głównego" (add to home screen), is shown when push is unavailable in Safari.
- **API:**
  - `GET /api/v1/push/config`: the VAPID public key.
  - `POST /api/v1/subscriptions`: create or update.
  - `DELETE /api/v1/subscriptions/{id}`.
- **SQLite tables:**
  - `subscriptions`: id, endpoint, keys, filters query string, lang, created_at, last_sent_at, last_checked_at, pending_count.
- **Detection, as a post-cycle step after each 5-min fetch cycle (ADR-0001), next to Discord:**
  1. For each subscription, compute its windows from the cached slots with the shared window rules (ADR-0004).
  2. A window is **new** if its `since` is later than the subscription's `last_checked_at`. This covers both "appeared" and "grew", because the new part has a fresh `since`. No separate snapshot per subscription is needed.
  3. A new subscription starts with `last_checked_at = now`, so it gets no notification for existing slots (silent baseline).
- **Rate limit (AC-9.5):**
  - If `last_sent_at` is less than 15 min ago, the new windows are added to `pending_count`.
  - The next allowed send contains the earliest new slot plus "+N nowe terminy".
- **Payload:**
  - an `ngsw` notification object with title and body, rendered in the subscription's `lang` from a small Python dictionary (ADR-0006);
  - a click URL `/?{filters}`.
  - It stays under 4 kB.
- **Secrets:** `VAPID_PRIVATE_KEY` in `.env` / GitHub secrets.
- **No limits** on subscriptions per IP or on facilities per subscription (owner's decision; traffic is low). The filters are still validated: `f` ids must name a known provider with a well-formed id, and invalid filters are rejected with 422.
- **Discord retirement (AC-9.4):** after phase 2 has been stable for a while, remove the Discord step, `notifications/discord_*` and the webhook secrets.

## Consequences

- New dependency: `pywebpush`. SQLite comes from the standard library.
- The checker load scales with subscriptions × windows. That is pure computation on cached data, with no extra facility fetches.
- iOS users must "Add to Home Screen" first.
