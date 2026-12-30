# PayGuard-AI setup guide

## Current setup and verification note (30 December 2026)

The dashboard API client uses the same-origin `/api/backend/api/v1` path. Local Vite configuration proxies that path to FastAPI; hosted Vercel uses a server-side proxy that attaches the service API key. Do not configure a browser-visible `VITE_API_KEY` or expose the service key to frontend code.

The current Alembic migration head is revision **013** (`013_transaction_lifecycle_integrity`). CI applies migrations against isolated PostgreSQL 16 services before running database-backed suites. The latest detailed implementation verification is [run #382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928): 356 Python unit/API tests, 20 PostgreSQL integration tests and 15 Playwright E2E tests passed. Documentation commit [run #383](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686301083) passed all three CI jobs.


**Status date: 21 December 2026.** This guide reflects the PostgreSQL-backed implementation and the current CI workflow.

## Requirements

| Tool | Version used by CI | Purpose |
|---|---:|---|
| Python | 3.12 | FastAPI and pytest |
| PostgreSQL | 16 | Application and test persistence |
| Node.js | 22 | Dashboard |
| npm | Bundled with Node.js | Dashboard dependencies |
| Playwright Chromium | Installed by Playwright | Browser E2E tests |

For the quickest local demonstration, use the Docker Compose workflow below. The manual PostgreSQL setup remains available for development and test work.

## Quick start with Docker Compose

From the repository root:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Wait for the database health check and API migration command to complete. Open the dashboard at `http://localhost:5173`, API liveness at `http://localhost:8000/`, and local API docs at `http://localhost:8000/docs`. Stop with `docker compose down`; this preserves the named database volume. Use `docker compose down -v` only when intentionally deleting local synthetic data.

The Compose stack is local development only. Change the default database password before using a shared machine, and never expose these ports publicly. The dashboard API client is currently hardcoded to the default local API address and does not send `X-API-Key`; custom API port settings and secured hosted deployments are not supported by this dashboard configuration. Do not put a production key in a browser-visible `VITE_*` variable.

## Clone and install

From PowerShell:

```powershell
git clone https://github.com/Atharvagarud137/PayGuard-AI.git
cd PayGuard-AI

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium
```

If PowerShell blocks activation, use the Python executable directly from `.venv\Scripts\python.exe` or adjust the local execution policy according to your organization's rules.

## Create local PostgreSQL databases

Create separate migration-owner and runtime roles, plus local development and disposable test databases, using your PostgreSQL administrator account. For example:

```sql
CREATE ROLE payguard_migrator LOGIN PASSWORD 'replace-with-a-strong-local-password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
CREATE ROLE payguard_app LOGIN PASSWORD 'replace-with-a-different-local-password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;

CREATE DATABASE payguard;
CREATE DATABASE payguard_api_test;
CREATE DATABASE payguard_e2e_test;

GRANT CONNECT ON DATABASE payguard TO payguard_migrator, payguard_app;
GRANT CONNECT ON DATABASE payguard_api_test TO payguard_migrator, payguard_app;
GRANT CONNECT ON DATABASE payguard_e2e_test TO payguard_migrator, payguard_app;
```

Connect to each database as the PostgreSQL administrator and configure its public schema:

```sql
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO payguard_migrator;
GRANT USAGE ON SCHEMA public TO payguard_app;

ALTER DEFAULT PRIVILEGES FOR ROLE payguard_migrator IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO payguard_app;
ALTER DEFAULT PRIVILEGES FOR ROLE payguard_migrator IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO payguard_app;
```

Use local-only credentials. Do not commit them or reuse production credentials. The migration role owns schema objects; the application role must never own tables or have schema CREATE privileges.

The test fixtures verify that migrations have been applied and never create or drop tables. Use disposable test databases only. Do not point tests at a development or production database.

## Run the backend in local development mode

In a PowerShell terminal from the repository root:

```powershell
$env:PAYGUARD_ENV = "development"
$env:DATABASE_URL = "postgresql+psycopg://payguard_app:replace-with-app-password@localhost:5432/payguard"
$env:PAYGUARD_MIGRATION_DATABASE_URL = "postgresql+psycopg://payguard_migrator:replace-with-migration-password@localhost:5432/payguard"

# Run migrations as a separate deployment step.
alembic upgrade head

# The API process uses only the runtime account.
uvicorn app.main:app --reload --reload-dir app --port 8000
```

The local development mode permits keyless service access only when `PAYGUARD_API_KEY` is not configured. Do not use this mode as a production security configuration.

Available local endpoints:

- Health/liveness: `http://localhost:8000/`
- Swagger UI: `http://localhost:8000/docs`
- OpenAPI: `http://localhost:8000/openapi.json`
- API base: `http://localhost:8000/api/v1`

The root endpoint is a basic liveness response. It does not prove PostgreSQL readiness.

## Run the dashboard

Open a second terminal:

```powershell
cd dashboard
npm ci
npm run dev
```

Vite serves the dashboard at `http://localhost:5173`.

To build it:

```powershell
npm run build
```

To run the configured linter:

```powershell
npm run lint
```

The dashboard API client currently hardcodes the local backend URL and does not send `X-API-Key`. It is therefore suitable only for a local development/test backend with no service key configured. Do not expose it as a production dashboard until an appropriate server-side credential flow is implemented. Never place a production API key in a browser-exposed `VITE_*` variable.

## Run Python unit and API tests

Use a dedicated API test database. Set `DATABASE_URL` to the restricted runtime role, `TEST_DATABASE_URL` to the same runtime URL, and `PAYGUARD_MIGRATION_DATABASE_URL` to the migration-owner URL.

```powershell
$env:PAYGUARD_ENV = "test"
$env:DATABASE_URL = "postgresql+psycopg://payguard_app:replace-with-app-password@localhost:5432/payguard_api_test"
$env:TEST_DATABASE_URL = $env:DATABASE_URL
$env:PAYGUARD_MIGRATION_DATABASE_URL = "postgresql+psycopg://payguard_migrator:replace-with-migration-password@localhost:5432/payguard_api_test"

alembic upgrade head
pytest tests/unit tests/api -v --tb=short
```

The root pytest fixtures do not create or drop tables. They verify that Alembic has already migrated the disposable database, then connect using the application role. This keeps schema ownership and DDL privileges out of the test/runtime process. Recreate the disposable test database before repeating a migration/test cycle. Do not reuse it for application development.

## Run Playwright E2E tests

The E2E suite uses a separate disposable database so browser tests cannot read or modify the Python/API test database.

In a backend terminal:

```powershell
$env:PAYGUARD_ENV = "test"
$env:PAYGUARD_ENABLE_TEST_ENDPOINTS = "true"
$env:PAYGUARD_TEST_RESET_TOKEN = "replace-with-at-least-32-random-test-characters"
$env:DATABASE_URL = "postgresql+psycopg://payguard_app:replace-with-app-password@localhost:5432/payguard_e2e_test"
$env:PAYGUARD_MIGRATION_DATABASE_URL = "postgresql+psycopg://payguard_migrator:replace-with-migration-password@localhost:5432/payguard_e2e_test"

alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
cd dashboard
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

From the repository root in a third terminal, use the same test-reset token:

```powershell
$env:PAYGUARD_ENV = "test"
$env:DATABASE_URL = "postgresql+psycopg://payguard_app:replace-with-app-password@localhost:5432/payguard_e2e_test"
$env:TEST_DATABASE_URL = $env:DATABASE_URL
$env:PAYGUARD_TEST_RESET_TOKEN = "replace-with-at-least-32-random-test-characters"

pytest tests/e2e -v --tb=short
```

The E2E fixture calls `POST /api/v1/test/reset` before each test. The backend must have the test-only route explicitly enabled and must use the same token. The reset endpoint is destructive and must never be enabled outside `PAYGUARD_ENV=test`.

## CI-equivalent commands

The GitHub Actions workflow separates the work into three jobs. Each database-backed job creates a migration-owner role and a restricted application role. Alembic connects with PAYGUARD_MIGRATION_DATABASE_URL; the API, pytest database fixtures, and E2E backend connect with DATABASE_URL:

```powershell
# Python syntax and migration checks
$env:PAYGUARD_MIGRATION_DATABASE_URL = "postgresql+psycopg://payguard_migrator:replace-with-migration-password@localhost:5432/payguard_api_test"
python -m compileall -q app tests
alembic heads
alembic history
alembic upgrade head

# Python tests
pytest tests/unit tests/api -v --tb=short

# Dashboard build
cd dashboard
npm ci
npm run build

# Dependency audits
pip-audit -r requirements.txt
npm audit --audit-level=high
```

The E2E job also installs Chromium, starts the FastAPI backend and Vite dashboard, then runs `pytest tests/e2e -v --tb=short`.

## Production configuration checklist

Production settings default to fail closed:

- Set `PAYGUARD_ENV=production`.
- Set an explicit PostgreSQL `DATABASE_URL`.
- Set `PAYGUARD_API_KEY` and `PAYGUARD_ADMIN_API_KEY`, each at least 32 characters.
- Set explicit `PAYGUARD_CORS_ORIGINS`; wildcard origins are rejected.
- Keep `PAYGUARD_ENABLE_TEST_ENDPOINTS=false`.
- Do not configure the test reset token or enable failure simulation.
- Terminate HTTPS at a trusted ingress/reverse proxy and apply gateway-level rate limiting.
- Use a secret manager and define key rotation/revocation procedures.

The current dashboard is not production-compatible with API-key enforcement because its browser client does not send a service key. The project has no built-in per-user authentication/RBAC, rate limiter, HSM, tokenization, or PCI DSS assessment. Do not claim PCI DSS compliance.

## Troubleshooting

- **Database connection failure:** verify PostgreSQL is running, the database exists, the URL uses `postgresql+psycopg://`, and credentials are correct.
- **No such table / missing trigger:** run `alembic upgrade head` against the same database used by the process/test.
- **Tests hang or alter data:** confirm the URL points to a dedicated disposable test database, never a shared development database.
- **Dashboard cannot reach API:** confirm backend port 8000, Vite port 5173, and development CORS defaults.
- **401 from the API:** check `PAYGUARD_ENV` and whether a service key is configured. Send `X-API-Key` when a key is required.
- **E2E reset fails:** ensure test mode, test endpoints enabled, and the exact same reset token in backend and pytest processes.


## Planned one-command setup

A supported Docker Compose environment is a roadmap item, not available setup currently. The target user experience is a one-command local synthetic lab startup with the API, PostgreSQL, scenario runner/worker and optional dashboard. The Compose design must keep migration ownership separate from runtime privileges, use local synthetic credentials, expose no production secrets and make test reset/failure injection unavailable in production configurations. Until this is delivered and tested, follow the manual setup above.


## Latest verified implementation CI (15 December 2026)

[GitHub Actions run #164](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49458469378) passed all three jobs: 275 Python unit/API tests (1 warning), 6 Playwright dashboard E2E tests (2 warnings), dashboard Oxlint (0 warnings/errors), and Python/JavaScript dependency audits. Python audit found no known vulnerabilities and npm audit found zero vulnerabilities. The workflow uses Node 24-compatible checkout/setup actions. CI provisions separate PostgreSQL services and applies migrations before database-backed tests. This is CI evidence, not a claim that the full suite or migrations were run locally.
