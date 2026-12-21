# Architecture Decision Records

Key technical decisions for the Free Court Finder web app (PRD: [`docs/prd.md`](../prd.md); tech design: [`docs/tech-design.md`](../tech-design.md); plan: [`docs/implementation-plan.md`](../implementation-plan.md)).

Format: a lightweight [MADR](https://adr.github.io/madr/). Each record has the context, the drivers, the options considered, the decision and its consequences.

Status values:
- `proposed`: written, waiting for the owner's approval.
- `accepted`: approved.
- `superseded by ADR-XXXX`: replaced by a later decision.

An accepted ADR is not edited. To change a decision, write a new ADR.

| ADR | Title | Status | Phase |
|---|---|---|---|
| [0001](0001-system-shape-single-service.md) | System shape: one service for the API, the fetch cycle and Discord | accepted | MVP |
| [0002](0002-backend-framework-fastapi.md) | Backend framework: FastAPI | accepted | MVP |
| [0003](0003-schedule-cache-and-refresh.md) | Schedule cache: fixed 5-min cycle, in memory + JSON files, per-facility fetch time | accepted | MVP |
| [0004](0004-api-contract-slots.md) | API contract: 30-min free slots per court with `since`, windows computed in the browser | accepted | MVP |
| [0005](0005-frontend-framework-angular.md) | Frontend framework: Angular (standalone, signals, zoneless) + Angular Material, static SPA | accepted | MVP |
| [0006](0006-i18n-approach.md) | i18n: runtime translations in Angular (Transloco) | accepted | MVP |
| [0007](0007-hosting-oci-docker-nginx.md) | Hosting: OCI VM, Docker Compose, nginx + certbot, images from GHCR, DuckDNS | accepted | MVP |
| [0008](0008-push-notifications-web-push.md) | Notifications: self-hosted Web Push (VAPID) + SQLite | accepted | Phase 2 |
