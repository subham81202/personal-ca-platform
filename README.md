# AI-Powered Personal CA Platform (India-First)

Development prototype built with **FastAPI (Python)** and **React + TypeScript**. Docker Compose includes PostgreSQL and Redis. Tax cases, calculation snapshots, return drafts, approvals and their audit events use PostgreSQL; other services still use memory and synchronous jobs. Use synthetic data. See the [implementation audit and test results](docs/06-blueprint-audit.md).

## Core Design Principles
- **Deterministic tax calculations** (`Decimal` arithmetic + versioned rule packs) strictly separated from AI explanations.
- **Deny-by-default authorization** with managed OIDC + MFA and tenant-scoped isolation.
- **Assisted filing only in v1** (`LIVE_FILING_ENABLED=false` hard guard until ERI registration and official ITD API authorization).

## Quick Start (Local Development)
1. Copy `.env.example` to `.env` and fill local-only values.
2. Start all services with Docker Compose:
   ```bash
   docker compose -f infrastructure/docker/docker-compose.yml up --build
   ```
3. Apply database migrations before using tax cases or drafts:
   ```bash
   docker compose -f infrastructure/docker/docker-compose.yml run --rm backend alembic upgrade head
   ```
   Open the landing page at `http://localhost:5173/`. Select **Try the demo** or visit `/workspace/` directly.
4. Verify API health:
   ```bash
   curl http://localhost:8000/api/v1/health
   ```
5. Run backend tests:
   ```bash
   cd backend
   python -m pip install -e ".[dev]"
   python -m pytest ../tests
   ```

The fast tests explicitly inject memory services. Set `PCA_TEST_DATABASE_URL` to a disposable PostgreSQL database to run the persistence checks, including an actual API process restart. The test role needs schema and role creation privileges. For local Python or browser runs, set `DATABASE_URL` to the host-accessible database URL (Compose publishes PostgreSQL on port 5433 by default) and run `alembic upgrade head` from `backend` first. Browser CI provisions its own migrated PostgreSQL service.

Only the configured development bypass seeds synthetic demo users, tenants, memberships and minimal client profiles. Managed OIDC users require a preprovisioned active user (`identity_provider_id` matching the verified subject), active tenant, owner membership and tenant-owned client profile. There is no automatic production identity provisioning or memory fallback on database failure.

The Docker frontend mounts the landing page, workspace entry, source, public assets and Vite configuration. File polling keeps hot reload working across Windows/Docker Desktop bind mounts. After changing Compose settings, apply them with `docker compose -f infrastructure/docker/docker-compose.yml up -d --no-deps frontend`. Package dependency changes still require rebuilding the frontend image.

## Repository Structure
- `backend/` — FastAPI modular monolith (`core`, `api/v1`, `modules`, `integrations`, `workers`, `db`)
- `frontend/` — React + TypeScript + Vite web application
- `tax_rules/` — Rule-pack schemas, curated source passages and a test-only pack with synthetic fixtures
- `tests/` — Unit, integration, security, and tax regression suites
- `infrastructure/` — Docker Compose and deployment templates
- `docs/` — Phase 1 scope, tax-year domain specification, risk register, and architecture docs
