# LinkPulse

A full-stack URL shortener with custom aliases, link expiration, click quotas, soft-delete code reservation, QR code generation, and click analytics—built with **FastAPI**, **SQLAlchemy (async)**, **PostgreSQL/Supabase**, and **React 19 + Vite**.

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Database Schema & Migrations](#database-schema--migrations)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Backend Setup](#backend-setup)
  - [Frontend Setup](#frontend-setup)
  - [Seed Data & Demo Accounts](#seed-data--demo-accounts)
- [Environment Variables](#environment-variables)
- [API Reference](#api-reference)
- [Frontend Routes](#frontend-routes)
- [Testing & Code Quality](#testing--code-quality)
- [UML Documentation](#uml-documentation)
- [Security & Validation](#security--validation)
- [Current Notes & Known Limitations](#current-notes--known-limitations)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- **Short URL creation & custom aliases**
  - Random Base62 short codes generated with Python's `secrets` module (default length: `7`).
  - Optional custom aliases matching `^[A-Za-z0-9_-]{3,32}$` with reserved-word protection and live availability checking (`GET /api/v1/workspace/links/check-alias`).
- **Expiration & click quotas**
  - Optional expiration timestamp (`expires_at`), maximum click quota (`max_clicks`), and manual enable/disable toggle (`is_active` / `status`).
  - Computed effective statuses: `ACTIVE`, `DISABLED`, `EXPIRED_BY_DATE`, `QUOTA_REACHED`.
- **Atomic redirection & soft delete**
  - `GET /{code}` claims clicks via a single atomic conditional `UPDATE` checking `deleted_at IS NULL`, `is_active`, `expires_at`, and `click_count < max_clicks`—preventing quota overruns under concurrent traffic.
  - Deleting a link performs a **soft delete** (`deleted_at` timestamp, `is_active = false`), preserving click history and permanently reserving the short code so it cannot be reused or hijacked.
  - Expired, disabled, and quota-exhausted links return `410 Gone`; unknown and deleted links return `404 Not Found`.
- **Non-blocking click analytics**
  - Click logging runs inside FastAPI `BackgroundTasks` after the `302` redirect is returned.
  - Parses browser, OS, and device type via `user-agents`, resolves country/city via `ipwho.is` with a thread-safe in-memory `TTLCache`, and records referrers.
  - Dashboard aggregations for KPI summary, time-series (hourly/daily), breakdowns (browser, OS, device, country, referrer), top links, and recent click activity.
- **QR code generation**
  - Backend PNG endpoint (`GET /api/v1/links/{code}/qr`).
  - Client-side QR Studio (`/qr`) with live preview, custom foreground/background colors, configurable size (`160–640px`), and PNG/SVG export.
- **Authentication**
  - JWT Bearer authentication (`PyJWT`) with `bcrypt` password hashing (`passlib`) and 72-byte password validation.
- **Dual API surfaces & mock mode**
  - Core REST API under `/api/v1` (snake_case).
  - Workspace BFF API under `/api/v1/workspace` (camelCase, tailored for the React dashboard).
  - Frontend supports `VITE_USE_MOCK=true` to run completely in the browser with `localStorage`.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12+, FastAPI, SQLAlchemy 2 (async), `asyncpg` (runtime), `psycopg` (Alembic), Alembic, Pydantic v2, `pydantic-settings`, PyJWT, Passlib (`bcrypt`), `httpx`, `user-agents`, `qrcode[pil]` |
| **Database** | PostgreSQL (Supabase compatible, including Transaction Pooler / PgBouncer); SQLite + `aiosqlite` for automated tests |
| **Frontend** | React 19, Vite 6, Tailwind CSS v4, TypeScript + JavaScript, React Router v7, Axios, Recharts, Framer Motion, GSAP, `lucide-react`, `qrcode` |
| **Tooling** | `pytest`, `ruff`, `black` (79-char line length), PlantUML |

---

## Project Structure

```text
linkpulse/
├── backend/
│   ├── alembic/
│   │   ├── env.py                        # Sync SQLAlchemy migration config (psycopg)
│   │   └── versions/
│   │       ├── b7c9d41e5a30_create_linkpulse_feature_tables.py
│   │       └── c8d1e2f3a4b5_add_deleted_at_to_short_links.py
│   ├── app/
│   │   ├── main.py                       # FastAPI app, CORS, lifespan, exception handlers
│   │   ├── core/
│   │   │   ├── base62.py                 # Base62 encode/decode & secure code generation
│   │   │   ├── cache.py                  # Thread-safe TTL cache for geolocation lookups
│   │   │   ├── config.py                 # Settings loaded from backend/.env
│   │   │   ├── link_errors.py            # Domain exceptions (not found, forbidden, gone)
│   │   │   ├── link_policy.py            # UTC helpers & effective link state evaluation
│   │   │   ├── qr.py                     # Server-side PNG QR generator
│   │   │   ├── security.py               # bcrypt hashing & JWT creation
│   │   │   ├── url_validation.py         # URL safety, SSRF, loop & alias validation
│   │   │   └── workspace_errors.py       # Field-aware workspace API errors
│   │   ├── db/
│   │   │   ├── session.py                # Async engine, Base metadata, PgBouncer support
│   │   │   └── models.py                 # Initial Supabase/UML ORM schema (legacy reference)
│   │   ├── domain/
│   │   │   └── enums.py                  # Shared enums for the initial UML schema
│   │   ├── models/                       # Active runtime ORM models (lp_* tables)
│   │   │   ├── user.py                   # lp_users
│   │   │   ├── short_link.py             # lp_short_links (includes soft-delete deleted_at)
│   │   │   └── click.py                  # lp_clicks
│   │   ├── repositories/                 # Data access: user, link, click, workspace
│   │   ├── schemas/                      # Pydantic schemas: user, token, link, analytics, workspace
│   │   ├── services/                     # Business logic: auth, link, analytics, workspace, workspace_analytics
│   │   └── routes/                       # health, auth, links, workspace, redirect, deps
│   ├── scripts/
│   │   └── check_db.py                   # Connectivity check (expects legacy 0001_init.sql tables)
│   ├── supabase/
│   │   └── migrations/
│   │       └── 0001_init.sql             # Initial UML/Supabase SQL schema (legacy reference)
│   ├── tests/                            # 10 test modules (unit, API & E2E)
│   ├── alembic.ini
│   ├── pyproject.toml                    # black & ruff config (line-length = 79)
│   ├── requirements.txt
│   ├── seed.py                           # Seeds demo users, links & click events into lp_* tables
│   └── .env.example
├── docs/
│   └── uml/                              # PlantUML (.puml) sources & rendered SVGs
└── frontend/
    ├── src/
    │   ├── api/                          # Axios client, links, analytics, mockAdapter
    │   ├── components/                   # Marketing site (.tsx), UI primitives, charts, QrModal
    │   ├── context/AuthContext.tsx       # Auth state & login/signup/logout actions
    │   ├── hooks/                        # useLinks, useAnalytics
    │   ├── layouts/DashboardLayout/
    │   ├── lib/                          # formatters, linkValidation, qr helpers
    │   ├── pages/                        # Home, Login, Signup (.tsx) & workspace/ (.jsx)
    │   ├── routes/workspaceRoutes.jsx    # Protected workspace routes & mock guard
    │   ├── store/sessionStore.js         # localStorage-backed external store (cross-tab sync)
    │   ├── App.tsx
    │   └── main.tsx
    ├── package.json
    ├── vite.config.ts
    └── .env.example
```

---

## Database Schema & Migrations

> **Important:** The repository currently contains **two schemas**:
> - **Active runtime schema (managed by Alembic):** `lp_users`, `lp_short_links`, `lp_clicks` (defined in `backend/app/models/`). All FastAPI routes, `seed.py`, and `pytest` tests use this schema.
> - **Initial UML/Supabase reference schema:** `users`, `short_links`, `click_events` (defined in `backend/supabase/migrations/0001_init.sql` and `backend/app/db/models.py`). Only `scripts/check_db.py` still checks for these table names.

### Active Tables (`lp_*`)

- **`lp_users`**: `id` (UUID PK), `username` (unique, max 50), `email` (unique, max 255), `hashed_password`, `is_active`, `created_at`.
- **`lp_short_links`**: `id` (UUID PK), `user_id` (FK → `lp_users.id`), `code` (unique, max 32 — never reused), `destination_url`, `expires_at`, `max_clicks` (`> 0`), `click_count` (`>= 0`), `is_active`, `created_at`, `deleted_at` (nullable timestamp for soft delete).
- **`lp_clicks`**: `id` (UUID PK), `link_id` (FK → `lp_short_links.id`), `clicked_at`, `browser`, `os`, `device_type`, `country`, `city`, `referrer`.

### Drivers & PgBouncer

- **FastAPI runtime** (`app/db/session.py`) converts `postgres://` / `postgresql://` URLs to `postgresql+asyncpg://`. Set `DB_USE_PGBOUNCER=true` when using Supabase's Transaction Pooler (port `6543`) so `statement_cache_size=0` is applied.
- **Alembic migrations** (`app/core/config.py`) convert `DATABASE_URL` to `postgresql+psycopg://` (sync driver) and pass `prepare_threshold=0` when `DB_USE_PGBOUNCER=true`.

---

## Getting Started

### Prerequisites

- **Git**
- **Python 3.12+**
- **Node.js 18+ and npm** (for the frontend)
- **PostgreSQL** or a **Supabase** project (not required to run the `pytest` suite or frontend mock mode)

### Backend Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/zadiow/linkpulse.git
   cd linkpulse
   ```

2. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv backend\.venv
   backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```
   *(On macOS/Linux, use `backend/.venv/bin/python`.)*

3. Copy `backend/.env.example` to `backend/.env` and configure `DATABASE_URL` and a strong `SECRET_KEY` (at least 32 bytes for HS256).

4. Apply Alembic migrations to create the active `lp_*` tables:
   ```powershell
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
   ```
   *(To preview the generated PostgreSQL DDL without a database, pass `--sql`.)*

5. *(Optional)* Seed demo users, links, and click analytics:
   ```powershell
   backend\.venv\Scripts\python.exe backend\seed.py
   ```

6. Start the FastAPI server:
   ```powershell
   backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
   ```
   - Liveness: `http://127.0.0.1:8000/api/v1/health`
   - DB readiness: `http://127.0.0.1:8000/api/v1/health/ready`
   - Swagger UI: `http://127.0.0.1:8000/docs`
   - ReDoc: `http://127.0.0.1:8000/redoc`

### Frontend Setup

1. Copy `frontend/.env.example` to `frontend/.env`:
   ```env
   VITE_USE_MOCK=false
   VITE_API_URL=http://localhost:8000/api/v1/workspace
   VITE_PUBLIC_SHORT_URL=http://localhost:8000
   ```
   > Set `VITE_USE_MOCK=true` to run the entire UI in the browser with `localStorage` and no backend required.
   > Always define `VITE_API_URL` in `frontend/.env` when using the real backend (see [Known Limitations](#current-notes--known-limitations)).

2. Install dependencies and start the Vite dev server:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   The app runs at `http://localhost:5173`. To build for production:
   ```powershell
   npm run build
   ```

### Seed Data & Demo Accounts

Running `backend/seed.py` creates these idempotent demo accounts and sample links (`campagneete`, `soutien2026`, `ancienflux`):

| Username | Email | Password |
| :--- | :--- | :--- |
| `demo` | `demo@linkpulse.example` | `demo12345` |
| `association` | `asso@linkpulse.example` | `asso12345` |
| `createur` | `createur@linkpulse.example` | `createur12345` |

If a demo link has been soft-deleted, re-running `seed.py` safely skips it instead of failing on the unique code constraint.

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DATABASE_URL` | *(required)* | PostgreSQL connection string (e.g. `postgresql+asyncpg://...`). Also supports `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` for Alembic. |
| `DB_USE_PGBOUNCER` | `false` | Set `true` when using Supabase Transaction Pooler (port `6543`). |
| `SECRET_KEY` | *(required)* | Secret used to sign JWTs (use >= 32 random bytes for HS256). |
| `ALGORITHM` | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | JWT expiration duration in minutes. |
| `PUBLIC_BASE_URL` | `http://localhost:8000` | Base URL used to build returned short URLs and block self-referencing destinations. |
| `SHORT_CODE_LENGTH` | `7` | Length of randomly generated Base62 short codes. |
| `MAX_CODE_GENERATION_ATTEMPTS` | `5` | Maximum retries when generating a unique short code. |
| `GEO_TIMEOUT_SECONDS` | `1.5` | Timeout for `ipwho.is` geolocation lookups. |
| `GEO_CACHE_TTL_SECONDS` | `3600` | TTL (seconds) for the in-memory geolocation cache. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed CORS origins. |

### Frontend (`frontend/.env`)

| Variable | Example | Description |
| :--- | :--- | :--- |
| `VITE_USE_MOCK` | `false` | `true` uses `mockAdapter.js` (`localStorage`); `false` calls FastAPI. |
| `VITE_API_URL` | `http://localhost:8000/api/v1/workspace` | Base URL for Workspace API calls. |
| `VITE_PUBLIC_SHORT_URL` | `http://localhost:8000` | Base URL used for displaying short links, QR codes, and loop checks. |

---

## API Reference

FastAPI also exposes interactive documentation at `/docs`, `/redoc`, and `/openapi.json`.

### Root & Health

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | Welcome message and `/docs` link |
| `GET` | `/health` | Public | Health check (`{"status": "healthy"}`) — duplicate of `/api/v1/health` |
| `GET` | `/api/v1/health` | Public | Liveness check (`{"status": "ok"}`) |
| `GET` | `/api/v1/health/ready` | Public | Readiness check running `SELECT 1` against the DB |

### Core Auth (`/api/v1/auth`)

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register (`username`, `email`, `password`) → `201 UserResponse` |
| `POST` | `/api/v1/auth/login` | Public | Authenticate (`email`, `password`) → Bearer JWT |
| `GET` | `/api/v1/auth/me` | Bearer | Return the current authenticated user |

### Core Links (`/api/v1/links`)

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/links` | Bearer | Create short link (`201`) |
| `GET` | `/api/v1/links` | Bearer | Paginated list of own non-deleted links (`?skip=&limit=`) |
| `GET` | `/api/v1/links/{code}/stats` | Owner | Link statistics (daily counts, browsers, OS, devices, countries) |
| `GET` | `/api/v1/links/{code}/qr` | Owner | Download QR code PNG (`image/png`) |
| `PATCH` | `/api/v1/links/{code}` | Owner | Update `destination_url`, `expires_at`, `max_clicks`, `is_active` |
| `DELETE` | `/api/v1/links/{code}` | Owner | Soft-delete link (`204`; code remains reserved) |

### Workspace API (`/api/v1/workspace`)

CamelCase API consumed by the React dashboard.

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/workspace/auth/register` | Public | Register (`firstName`, `lastName`, `email`, `password`, optional `username`) → token + user (`201`) |
| `POST` | `/api/v1/workspace/auth/login` | Public | Log in → token + user |
| `GET` | `/api/v1/workspace/auth/me` | Bearer | Return current user |
| `GET` | `/api/v1/workspace/links/check-alias` | Bearer | Check alias validity & availability (`?alias=...`; includes soft-deleted codes) |
| `GET` | `/api/v1/workspace/links` | Bearer | List all own non-deleted links |
| `POST` | `/api/v1/workspace/links` | Bearer | Create short link (`201`) |
| `GET` | `/api/v1/workspace/links/{ref}` | Owner | Get link by UUID or alias/code |
| `PATCH` | `/api/v1/workspace/links/{ref}` | Owner | Update destination, expiry, quota, `status` (`ACTIVE`/`DISABLED`), or alias |
| `DELETE` | `/api/v1/workspace/links/{ref}` | Owner | Soft-delete link (`200 {"deleted": true, "id": ...}`) |
| `GET` | `/api/v1/workspace/analytics/summary` | Bearer | KPI summary (`?range=24h\|7d\|30d\|90d`, optional `?link_id=`) |
| `GET` | `/api/v1/workspace/analytics/timeseries` | Bearer | Click series (`?range=`, `?group_by=day\|hour`, optional `?link_id=`) |
| `GET` | `/api/v1/workspace/analytics/breakdown` | Bearer | Breakdown (`?dimension=browser\|os\|device\|country\|referrer`, `?range=`, optional `?link_id=`) |
| `GET` | `/api/v1/workspace/analytics/top-links` | Bearer | Top 6 links (`?range=`) |
| `GET` | `/api/v1/workspace/analytics/recent-clicks` | Bearer | Recent clicks (`?limit=1..100`, optional `?link_id=`) |

### Redirection

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/{code}` | Public | Atomically claims a click, enqueues analytics logging, and responds with `302` (`404` if missing/deleted, `410` HTML if expired/quota reached/disabled) |

---

## Frontend Routes

| Route | Access | Description |
| :--- | :--- | :--- |
| `/` | Public | Landing & marketing experience |
| `/login` | Guest only | Sign in (redirects authenticated users to `/dashboard`) |
| `/signup` | Guest only | Create account |
| `/expired` | Public | `410` link-expired/unavailable UI page |
| `/dashboard` | Protected | Overview KPIs, clicks area chart, breakdowns, top links & recent activity |
| `/links/new` | Protected | Shorten link form with live alias availability, expiry rules & QR preview |
| `/links` | Protected | Manage links table (search, filter, sort, pagination, edit, toggle, QR, delete) |
| `/links/:id` | Protected | Per-link analytics, quota bar, actions & QR preview |
| `/qr` | Protected | QR Studio (color/size customization, PNG & SVG download; supports `?link=ID`) |
| `/app/*` | Redirect | Legacy redirect to `/dashboard` |
| `*` | Public | `404` Not Found page |

---

## Testing & Code Quality

Backend tests run against an isolated temporary **SQLite (`aiosqlite`)** database per test—no PostgreSQL connection is needed. Set `SECRET_KEY` if `backend/.env` is not present:

```powershell
# Run the full backend test suite (unit, API & E2E)
$env:SECRET_KEY = "test-secret-key-at-least-32-bytes-long-ok"
Push-Location backend
.venv\Scripts\python.exe -m pytest -v

# Lint & formatting checks (line length 79 per backend/pyproject.toml)
.venv\Scripts\ruff.exe check app alembic seed.py tests
.venv\Scripts\black.exe --check app alembic seed.py tests

# Validate Alembic migration SQL offline
$env:DATABASE_URL = "postgresql://user:pass@localhost:5432/db"
.venv\Scripts\alembic.exe upgrade head --sql
Pop-Location
```

Test modules in `backend/tests/`:
- `test_base62.py` — Base62 encoding, decoding, and code generation
- `test_url_validation.py` — SSRF, loopback/private IP, loop, and alias rules
- `test_link_policy.py` — Link status evaluation & UTC normalization
- `test_analytics.py` — User-Agent parsing, GeoIP caching/fallback, TTL cache, QR PNG
- `test_auth_api.py` — Core auth flows
- `test_links_api.py` — Creation, redirect, expiry, quota, Base62 codes
- `test_links_management.py` — Pagination, updates, ownership, CORS, soft delete & non-reuse
- `test_analytics_api.py` — Click aggregation, QR endpoint, ownership
- `test_workspace_api.py` — Workspace auth, CRUD, soft-delete alias checks, analytics
- `test_endpoints_e2e.py` — Root/health/readiness, OpenAPI contract check for all 28 endpoints, full lifecycle, analytics exclusion on soft delete, and alias rename collision checks

---

## UML Documentation

The initial design diagrams live in `docs/uml/`:

### Use-Case Diagram

![LinkPulse Use-Case Diagram](docs/uml/use-case.svg)

Source: [docs/uml/use-case.puml](docs/uml/use-case.puml)

### State Diagram (Link Lifecycle)

![LinkPulse State Diagram](docs/uml/state.svg)

Source: [docs/uml/state.puml](docs/uml/state.puml)

### Sequence Diagram (Redirect & Async Analytics)

![LinkPulse Sequence Diagram](docs/uml/sequence.svg)

Source: [docs/uml/sequence.puml](docs/uml/sequence.puml)

### Activity Diagram (Short URL Creation & Redirection)

![LinkPulse Activity Diagram](docs/uml/activity.svg)

Source: [docs/uml/activity.puml](docs/uml/activity.puml)

### Class Diagram (Domain Model)

![LinkPulse Class Diagram](docs/uml/class.svg)

Source: [docs/uml/class.puml](docs/uml/class.puml)

---

## Security & Validation

- **Destination URL filtering (`app/core/url_validation.py`):**
  - Allows only `http` and `https` schemes.
  - Rejects embedded credentials (`user:pass@host`), invalid ports, `localhost`, `.localhost`/`.local`/`.internal` suffixes, loopback/private/link-local/reserved/multicast/unspecified IPs, and self-referencing URLs matching `PUBLIC_BASE_URL`.
- **Reserved short codes:** `api`, `auth`, `docs`, `favicon.ico`, `health`, `links`, `login`, `openapi.json`, `redoc`, `register`, `static`.
- **Password & JWT handling:** `bcrypt` hashing via `passlib` (72-byte max enforced), HS256 JWT tokens validated against active DB users on every protected request.
- **Ownership enforcement:** Every read/update/delete/stats/QR endpoint verifies `link.user_id == current_user.id` (`403 Forbidden` otherwise).

---

## Current Notes & Known Limitations

- **Frontend API URL fallback:** `frontend/src/api/client.js` defaults to `http://localhost:8000` if `VITE_API_URL` is unset. Always set `VITE_API_URL=http://localhost:8000/api/v1/workspace` in `frontend/.env`.
- **Legacy schema files:** `backend/supabase/migrations/0001_init.sql`, `backend/app/db/models.py`, and `backend/scripts/check_db.py` reflect the initial schema (`users`, `short_links`, `click_events`), not the active Alembic `lp_*` tables.
- **Planned hardening items (from the UML comparison):**
  - Case-insensitive email uniqueness (`lower(email)` index and normalization on register/login).
  - Preventing `max_clicks` from being lowered below `click_count` during updates.
  - Skipping external `ipwho.is` calls for private/loopback visitor IPs.
  - Retrying random code generation on `INSERT` `IntegrityError` collisions.
- **Language consistency:** The backend HTML `410 Gone` page (`app/routes/redirect.py`) and `seed.py` sample codes are in French, while the REST API messages and React UI are in English.
- **SQLite tests vs. PostgreSQL:** Automated tests run on SQLite/`aiosqlite`, so PostgreSQL-specific behavior (PgBouncer options, native `TIMESTAMPTZ`, case sensitivity) should also be verified against Postgres before production deployment.
- **Duplicate health route:** Both `/health` and `/api/v1/health` are currently registered.
- **Workspace user names:** `lp_users` only persists `username`; `firstName`/`lastName` returned by `/workspace/auth/me` and `/login` are derived by splitting `username`.
- **Reserved codes vs. frontend routes:** If frontend and backend are served under the same origin, consider adding `dashboard`, `signup`, `qr`, `expired`, and `app` to `RESERVED_CODES`.

---

## Contributing

Contributions are welcome. Please open an issue or submit a pull request, and keep backend code formatted to match `backend/pyproject.toml` (`line-length = 79`, `ruff`, `black`) with passing `pytest` tests.

## License

TBD
