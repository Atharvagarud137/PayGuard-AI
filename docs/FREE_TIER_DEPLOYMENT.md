# Free-tier hosted demo deployment

> **Status note (30 December 2026):** This document describes an alternative Cloud Run/container deployment path. It is not the current hosted topology. The portfolio deployment uses separate Vercel projects for the dashboard and FastAPI backend, with Neon PostgreSQL and a same-origin dashboard proxy. See [Vercel backend deployment](VERCEL_BACKEND_DEPLOYMENT.md). Do not infer that Cloud Run is deployed or active from this guide.


This guide deploys the dashboard to Vercel, the FastAPI API to Google Cloud Run, and PostgreSQL to Neon. It is intended only for a portfolio demonstration with synthetic data. Cloud Run can scale to zero, so the first request after inactivity may still experience a cold start. Free-tier usage is limited and does not guarantee a zero bill.

## 1. Create the Neon database

1. Create a Neon project and database. Prefer a region close to the Cloud Run region you select (Mumbai, `asia-south1`) to reduce database round-trip latency. Keep the project on the free plan.
2. In the Neon SQL Editor, connect as the project owner and create a restricted runtime role. Use a newly generated password, not a password from another service:

```sql
CREATE ROLE payguard_app LOGIN PASSWORD 'REPLACE_WITH_A_LONG_RANDOM_PASSWORD';
GRANT CONNECT ON DATABASE neondb TO payguard_app;
GRANT USAGE ON SCHEMA public TO payguard_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO payguard_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO payguard_app;
REVOKE UPDATE, DELETE, TRUNCATE, TRIGGER ON TABLE public.audit_events FROM payguard_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO payguard_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO payguard_app;
```

If your Neon database is not named `neondb`, substitute its actual database name. Keep the Neon project-owner URL for migrations only; use the restricted `payguard_app` URL at runtime.

3. Copy both connection strings. Convert each URL scheme from `postgresql://` to `postgresql+psycopg://` and retain SSL settings such as `sslmode=require`. Do not paste either URL into GitHub or chat.

## 2. Build and deploy the API to Cloud Run

The repository now includes a lean production `Dockerfile` and `requirements-cloudrun.txt`. The container runs the existing FastAPI application on the port supplied by Cloud Run. It does not run database migrations automatically at container startup; migrations must run once as a separate job before the service receives traffic.

1. In Google Cloud Console, create or select a project and enable billing. Cloud Run requires a billing account even when usage stays within its free tier.
2. Open Cloud Run and create a service. Choose deployment from a source repository (connect this GitHub repository if it is not already connected), select branch `main`, and use the repository root as the build context. Cloud Build should detect the root `Dockerfile`.
3. Set region to `asia-south1 (Mumbai)`.
4. Set authentication to **Allow unauthenticated invocations**. This is needed because the Vercel server-side proxy calls Cloud Run; application access remains protected by the service API key. Do not put the API key in the frontend.
5. Configure these runtime environment variables. Enter credentials through the Secret Manager integration where possible, rather than plain environment-variable values:

| Variable | Value |
|---|---|
| `PAYGUARD_ENV` | `production` |
| `DATABASE_URL` | Neon URL for the restricted `payguard_app` role |
| `PAYGUARD_API_KEY` | Random secret of at least 32 characters |
| `PAYGUARD_ADMIN_API_KEY` | A different random secret of at least 32 characters |
| `DB_POOL_SIZE` | `1` |
| `DB_MAX_OVERFLOW` | `0` |

Do not configure `PAYGUARD_ENABLE_TEST_ENDPOINTS` or `PAYGUARD_TEST_RESET_TOKEN`. Do not expose the admin key to Vercel or the browser. The small database pool is intentional for a scale-to-zero demo using a hosted database; review connection limits before increasing Cloud Run maximum instances.

6. For a low-cost demo, use request-based billing, minimum instances `0`, maximum instances `2`, and start with `1` vCPU and `512 MiB` memory. Keep concurrency at a modest default and monitor database connections.
7. Deploy and copy the generated HTTPS service URL, for example `https://payguard-api-<hash>-as.a.run.app`. The root endpoint should return the gateway health message. This confirms process liveness only, not database readiness.

### Run database migrations once

Do not run `alembic upgrade head` in every API container startup. Multiple instances may start concurrently. Run it as a one-off Cloud Run Job using the same image:

- Create a Cloud Run Job named `payguard-migrate` in `asia-south1`.
- Use the same container image as the API service.
- Set the container command to `alembic` and arguments to `upgrade`, `head`.
- Configure `PAYGUARD_ENV=production`, `DATABASE_URL` (restricted runtime URL), `PAYGUARD_MIGRATION_DATABASE_URL` (Neon owner URL), `PAYGUARD_API_KEY`, and `PAYGUARD_ADMIN_API_KEY`. The app settings module validates the production keys even for the migration process.
- Execute the job once and confirm it exits successfully before testing the API.

Keep the owner migration URL only on this job. Do not add it to the long-running API service.

## 3. Configure the Vercel dashboard

The Vercel project should use this same GitHub repository with **Root Directory = `dashboard`**. Keep the existing Vite build settings:

- Build Command: `npm run build`
- Output Directory: `dist`
- Install Command: `npm install`

Set these variables in the Vercel Production environment:

| Variable | Value |
|---|---|
| `PAYGUARD_API_ORIGIN` | Cloud Run HTTPS service origin, without an API path |
| `PAYGUARD_API_KEY` | The same service key configured on Cloud Run |

These are server-side variables read by `dashboard/proxy.ts`. Do not prefix them with `VITE_`; Vite variables are bundled into browser code. Do not configure the admin key in Vercel. Redeploy Vercel after changing the values.

The dashboard calls the same-origin Vercel proxy at `/api/backend/*`. The proxy attaches `X-API-Key` server-side and forwards only GET/POST requests. The browser never receives the service key. This is a shared demo credential, not user authentication, tenant isolation, rate limiting, or abuse prevention.

## 4. Verify the deployment

1. Open the Vercel production URL and confirm browser developer tools show requests to the Vercel `/api/backend/*` path, not `localhost` or `127.0.0.1`.
2. Confirm dashboard summary, transactions, cards, and scenario-run endpoints return successful responses.
3. Use only synthetic cards and transactions. Exercise a harmless read first, then a synthetic transaction lifecycle and a scenario run.
4. Inspect Cloud Run service and job logs for startup, migration, and database errors. Never publish logs containing connection strings or credentials.
5. Measure the first request after inactivity separately from subsequent warm requests. Cloud Run can scale to zero, so cold starts are still possible.
6. Capture screenshots only after the dashboard has loaded real API responses. Label the deployment as a free-tier demo and do not imply production readiness.

## 5. Cost and security limitations

- Cloud Run has an always-free allowance for request-based billing, including 2 million requests, 180,000 vCPU-seconds, and 360,000 GiB-seconds per month. The allowance is aggregated by billing account and applies subject to Google's region and pricing rules. Mumbai (`asia-south1`) is listed as a Tier 1 region. Check current pricing and usage before relying on a zero bill.
- A billing account is still required. Outbound data transfer, Artifact Registry storage/builds, Secret Manager usage, logging, and other Google Cloud products may incur charges outside their own free allowances.
- Minimum instances set to zero saves idle compute cost but means the first request after inactivity may be slower. Keeping an instance warm is not guaranteed to be free.
- Neon free-plan limits, retention, and availability can change. Confirm current terms in the Neon dashboard.
- The shared API key is not end-user authentication. Do not expose this demo to untrusted users or use real payment/card data.
- This is a synthetic-data portfolio demo, not a production payment service, PCI DSS-certified system, or highly available deployment.

## 6. Rollback

Keep the previous Render service available until Cloud Run has passed the verification checklist. If the new backend fails, restore the previous Render HTTPS origin in Vercel's `PAYGUARD_API_ORIGIN` variable and redeploy the dashboard. Do not delete the old service or database during the migration.
