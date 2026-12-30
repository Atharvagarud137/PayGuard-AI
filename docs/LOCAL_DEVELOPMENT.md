# Local development with Docker Compose

## Current dashboard-to-API routing (30 December 2026)

The frontend API client uses the same-origin path `/api/backend/api/v1`. In local development, `dashboard/vite.config.ts` proxies `/api/backend/*` to `http://127.0.0.1:8000` and strips the `/api/backend` prefix. Start FastAPI and Vite using the local workflow; the browser does not need a hardcoded backend URL or a browser-visible API key.

In the hosted Vercel deployment, `dashboard/proxy.ts` forwards the same path to the configured backend origin and attaches `X-API-Key` from server-side environment variables. The local Vite proxy is not an authentication boundary. Keep local synthetic services private and never put service/admin keys in `VITE_*` variables.


## Requirements

- Docker Engine or Docker Desktop with the Compose v2 plugin.
- Ports 5432, 8000 and 5173 available.

## Start

1. Copy the example environment file: cp .env.example .env (PowerShell: Copy-Item .env.example .env).
2. Change the local-only database password if the machine is shared.
3. Run docker compose up --build.
4. Wait for PostgreSQL health and the API migration command to finish.
5. Open the dashboard at http://localhost:5173 and API docs at http://localhost:8000/docs.

The API applies Alembic migrations on container start. PostgreSQL data persists in the named payguard-postgres volume. Stop the stack with docker compose down; use docker compose down -v only when intentionally deleting the local database volume.

## Troubleshooting

- Port conflict: change POSTGRES_PORT, API_PORT or DASHBOARD_PORT in .env.
- API cannot reach PostgreSQL: inspect docker compose logs db api; the API waits for the database health check.
- Migration failure: inspect the API logs before retrying; do not manually mark migrations as applied.
- Dashboard cannot reach API: verify FastAPI is healthy on port 8000 and Vite is running. The Vite proxy forwards `/api/backend/*` to `http://127.0.0.1:8000` and strips the prefix; inspect `dashboard/vite.config.ts` if this route is changed.
- Fresh reset: stop containers and remove the volume only if all local synthetic data can be discarded.

## Security boundary

This Compose stack is for local synthetic development only. The default database password is intentionally obvious and is not suitable for a shared or internet-facing environment. Do not expose the ports publicly, use real PAN/CVV data, or reuse production credentials. The Compose file is not a production deployment configuration. The dashboard is served by Vite's development server, not a hardened static web server.

## Staging

The hosted portfolio deployment uses separate Vercel projects for the dashboard and FastAPI backend, with Neon PostgreSQL. The dashboard's server-side Vercel proxy forwards `/api/backend/*` to the configured backend origin and attaches `X-API-Key` from server-only environment variables. See [Vercel backend deployment](VERCEL_BACKEND_DEPLOYMENT.md). The Vite local proxy and Vercel hosted proxy are separate implementations of the same browser-facing API path.
