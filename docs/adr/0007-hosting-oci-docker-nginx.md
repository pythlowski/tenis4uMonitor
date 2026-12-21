# ADR-0007: Hosting: the existing OCI VM, Docker Compose, nginx + certbot, images from GHCR

- Status: accepted
- Date: 2026-11-30
- Related: PRD OQ-6, NFR-02, NFR-03, PRD §14 (Web Push requires HTTPS), ADR-0001, ADR-0002, ADR-0003, ADR-0004, ADR-0005, ADR-0008

## Context

The monitor already runs on an Oracle Cloud (OCI) VM:
- as a systemd unit (`tenis4uscript.service`) in a Python venv;
- deployed by a GitHub Actions workflow on push to `main`, which SSHes in, pulls, writes `.env` from secrets and restarts the service.

Today the deploy workflow runs even when tests fail.

After ADR-0001, a single service `courtfinder` (FastAPI + uvicorn, one worker) replaces the monitor. It runs the 5-min fetch cycle, Discord and the API, and keeps state in memory plus `cache/` and `snapshots/` on disk (ADR-0003).

The web app additionally needs:
- a public **HTTPS** address (required for Web Push and the PWA in phase 2);
- the static Angular build (ADR-0005).

A database may be added in the future (SQLite in phase 2, ADR-0008; possibly Postgres later).

## Decision drivers

- Cost: free or nearly free.
- Reuse the existing VM, whose outbound IP is known to work with twojtenis.
- A reproducible environment, locally and on the server, that makes adding a database later a configuration change, not a server reinstall.
- Only tested builds reach production.
- The small VM should not have to build anything.

## Options considered

### Where to run

- **A. The existing OCI VM (chosen)**: free and already set up. A single point of failure, which is acceptable.
- **B. PaaS (Fly.io / Render / Railway) + static host**: free tiers sleep, which stops the 5-min cycle and Discord. A new IP is a risk for twojtenis.

### Web server / TLS

- **A. Caddy**: automatic HTTPS, minimal config.
- **B. nginx + certbot (chosen by the owner)**: ubiquitous and well known. In Docker it needs a certbot container for issuing and renewing certificates (HTTP-01 webroot), plus an nginx reload after renewal, which is roughly 1–2 h more setup than Caddy.

### Packaging

- **A. systemd + venv, as today**: no new layer, but the server needs Python and pip managed by hand, and a database would be installed directly on the host.
- **B. Docker Compose (chosen)**:
  - the same stack locally and on the server;
  - a database later is one more service with a volume;
  - rollback means running the previous image tag.

### Where images are built

- **A. In CI, pushed to GitHub Container Registry (GHCR), pulled by the server (chosen)**:
  - the VM builds nothing, so it needs neither Node nor pip;
  - it only pulls changed layers.
- **B. On the server (`git pull && docker compose build`)**: no registry, but an Angular build may not fit in the memory of a 1 GB VM.

### Domain (OQ-6)

- **A. An own domain or a subdomain of an existing one**: more trustworthy, ~10–60 zł/year.
- **B. A free DuckDNS subdomain (chosen for now)**: zero cost. It can be swapped for an own domain later by changing DNS and the nginx `server_name`, after which certbot issues a new certificate.

## Decision

**OCI VM + Docker Compose. nginx + certbot. Images built in CI and pulled from GHCR. DuckDNS for now.**

Compose services:

| Service | Image | Role |
|---|---|---|
| `backend` | `ghcr.io/<owner>/courtfinder-backend:<sha>` (Python slim) | uvicorn, one worker (ADR-0002): API, fetch cycle, Discord. Listens only on the internal Docker network |
| `web` | `ghcr.io/<owner>/courtfinder-web:<sha>` (nginx + Angular build, multi-stage) | ports 80/443: serves the app and proxies `/api/*` to `backend:8000` |
| `certbot` | `certbot/certbot` | issues and renews the Let's Encrypt certificate via the webroot shared with `web`; renewal runs every 12 h, followed by an nginx reload |

Volumes:
- `state` (`cache/`, `snapshots/`, and the SQLite file in phase 2): mounted into `backend`;
- `certs`: shared by `web` and `certbot`;
- `certbot-webroot`.

**Deploy pipeline** (GitHub Actions, on push to `main`):
1. Python tests, frontend unit tests (Vitest) and the frontend build. **Stop if anything fails.**
2. Build both images and push them to GHCR, tagged with the commit SHA and `latest`.
3. Over SSH:
   1. write `.env` from secrets;
   2. upload `docker-compose.yml`;
   3. `docker compose pull && docker compose up -d`;
   4. `docker image prune -f`.
4. A GHCR cleanup step keeps the last ~5 versions of each image, so storage stays within the limits below.

**GHCR limits** (GitHub Free, as of writing; verify on the billing page):
- **Public** repository/package: free, no storage or transfer limits.
- **Private**: 500 MB of Packages storage and 1 GB of data transfer per month are included.
  - Pulls from GitHub Actions don't count.
  - Pulls by the OCI server do count.
- Expected usage:
  - the backend image is ~60–80 MB compressed and the web image ~25 MB;
  - a typical deploy pulls only the changed code layer, a few MB;
  - a full pull happens only when the base image or the dependencies change.
  
  Fine within the private limits, given the cleanup step.
- **Checked 2026-12-21:** the repository is public, so the images are published as public packages and none of these limits apply.

## Consequences

- New repo files:
  - `backend/Dockerfile` (or `Dockerfile.backend`) and `web/Dockerfile` (multi-stage: Node build → nginx);
  - `deploy/docker-compose.yml`, `deploy/nginx/*.conf`;
  - an updated `.github/workflows/deploy.yml`.
- One-time server setup (checklist in the tech design):
  - install Docker + the compose plugin;
  - open ports 80/443 in the OCI security list and the VM firewall;
  - DuckDNS record + token;
  - first certificate issuance;
  - no `docker login` needed: the images are public;
  - stop and disable `tenis4uscript.service`;
  - move the existing `snapshots/` into the `state` volume, so Discord doesn't re-baseline.
- nginx headers:
  - long cache for hashed assets;
  - `no-cache` for `index.html`;
  - `no-store` for `/api` (ADR-0004);
  - gzip;
  - basic security headers.
- **Future database:**
  - the backend reads a `DATABASE_URL`;
  - a local Postgres is one more Compose service with a volume (RAM permitting on the VM), or the URL points to an external managed Postgres;
  - that choice gets its own ADR when a database is actually needed.
- VM capacity (checked 2026-11-30): 5.8 GiB RAM total, ~5.1 GiB available, no swap.
  - It has ample room for `backend` + `web` + `certbot`, and for a local Postgres container later if that option is chosen.
  - The image build stays in CI regardless (option A), to keep deploys fast and the VM free of build tooling.
