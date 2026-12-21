# Local development with Docker Compose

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
- Dashboard cannot reach API: verify the browser can reach http://localhost:8000; the frontend is browser-side and must use a host-reachable URL, not the Compose service name api.
- Fresh reset: stop containers and remove the volume only if all local synthetic data can be discarded.

## Security boundary

This Compose stack is for local synthetic development only. The default database password is intentionally obvious and is not suitable for a shared or internet-facing environment. Do not expose the ports publicly, use real PAN/CVV data, or reuse production credentials. The Compose file is not a production deployment configuration. The dashboard is served by Vite's development server, not a hardened static web server.

## Staging

The dashboard can be built and hosted separately, but the current API URL is browser-visible configuration. A Vercel deployment requires a separately reachable API, HTTPS, restrictive CORS configuration and a deployment-specific VITE_API_BASE_URL. No backend hosting target or production CORS policy is configured by this repository, so a live Vercel staging deployment is not claimed.
