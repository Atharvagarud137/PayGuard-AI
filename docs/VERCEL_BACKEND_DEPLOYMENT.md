# Vercel FastAPI backend deployment

## Current deployment status (30 December 2026)

The Vercel dashboard and FastAPI backend projects are deployed for the portfolio demonstration, with Neon PostgreSQL behind the API and the dashboard's same-origin proxy attaching the service key server-side. Both Vercel deployment status checks succeeded for main commit `3ff4b2edd6cc21343d32668e7deaa7a986c111e9`.

The deployment check confirms Vercel completed deployment for the commit; it does not by itself prove all hosted transaction mutations, refund flows, backup/restore, failover or operational recovery. Use the verification checklist below for those workflows and record the result separately. Keep synthetic data only.


This guide deploys the existing FastAPI application as a Vercel Python Function. The React dashboard remains a separate Vercel project rooted at `dashboard/`; PostgreSQL remains on Neon.

This is a portfolio-demo deployment using synthetic data only. It is not a production payment service.

## Architecture

- Dashboard: existing Vercel project, Root Directory `dashboard`.
- API: new Vercel project connected to this repository, Root Directory `.` (repository root).
- Database: existing Neon PostgreSQL project.
- Browser-to-API traffic: the dashboard's existing same-origin Vercel proxy at `/api/backend/*`. The proxy attaches `X-API-Key` server-side.

The FastAPI application is exported from `app/main.py`. Vercel's FastAPI framework preset detects this supported entrypoint; no custom API wrapper or Uvicorn start command is required.

## 1. Check the Neon region first

Vercel Functions are configured for Mumbai (`bom1`) in the repository's `vercel.json`, which is a sensible starting point for the dashboard's expected Indian audience. For database-heavy requests, the function should be in the same region as Neon or as close as possible.

Before deploying, confirm the Neon project's region. If it is not Mumbai / AWS `ap-south-1`, either move the Neon database to a matching region (only if safe and practical) or change the `regions` value in `vercel.json` to the closest supported Vercel region. Do not move or recreate the database just for this experiment without a backup and a tested migration plan.

Use Neon's pooled connection string for the runtime `DATABASE_URL` where available. Convert its scheme from `postgresql://` to `postgresql+psycopg://`, preserve SSL parameters, and keep the owner/migration URL separate.

## 2. Create the backend Vercel project

1. In Vercel, select **Add New → Project** and import `Atharvagarud137/PayGuard-AI`.
2. Name the project something clear, such as `payguard-ai-api`.
3. Set **Root Directory** to the repository root (`./`), not `dashboard`.
4. Leave Framework Preset on **FastAPI** if detected. If it is not detected, select FastAPI.
5. Do not enter a Node build command, output directory, or Uvicorn start command. Vercel detects the ASGI app and deploys it as a Python Function.
6. Deploy only after adding the required Production environment variables below. The first deployment of a new project can become its Production deployment.

## 3. Configure backend environment variables

Add these under the backend project's **Settings → Environment Variables**. Use Production initially; add Preview variables separately only if preview deployments will be tested.

| Variable | Value |
|---|---|
| `PAYGUARD_ENV` | `production` |
| `DATABASE_URL` | Neon pooled URL for the restricted `payguard_app` runtime role, using `postgresql+psycopg://` |
| `PAYGUARD_API_KEY` | A newly generated random secret of at least 32 characters |
| `PAYGUARD_ADMIN_API_KEY` | A different random secret of at least 32 characters |
| `DB_POOL_SIZE` | `1` |
| `DB_MAX_OVERFLOW` | `0` |

Do not set `PAYGUARD_MIGRATION_DATABASE_URL` on the running API project. Do not enable test endpoints. Never use a `VITE_*` prefix for secrets, and never expose the admin key to the dashboard project or browser.

The small SQLAlchemy pool is intentional for serverless execution. Neon pooled connections help avoid opening an unbounded number of direct PostgreSQL connections as function instances scale.

## 4. Apply database migrations once

Vercel Functions are request handlers, not a place to run migrations on every cold start. Run migrations once from a trusted local environment or a one-off deployment job, before routing dashboard traffic to the new API.

1. Set `PAYGUARD_ENV=production` and the required production API/admin keys in your local shell.
2. Set `PAYGUARD_MIGRATION_DATABASE_URL` to the Neon owner/migration URL, converted to `postgresql+psycopg://`.
3. Run:

```bash
alembic upgrade head
```

4. Confirm the command completes successfully. Remove the migration-owner URL and temporary environment values from the shell/session afterwards.

Keep the long-running API's `DATABASE_URL` restricted to the least-privilege `payguard_app` role. Do not grant the runtime role schema-creation or audit-history mutation privileges.

## 5. Connect the existing dashboard proxy

After the backend project deploys, copy its HTTPS deployment origin, for example `https://payguard-ai-api-<deployment>.vercel.app`.

In the existing dashboard Vercel project (Root Directory `dashboard`), open **Settings → Environment Variables** and set:

| Variable | Value |
|---|---|
| `PAYGUARD_API_ORIGIN` | Backend deployment origin only, with no path or trailing API route |
| `PAYGUARD_API_KEY` | The same service API key configured on the backend |

The existing dashboard proxy reads these server-side values and adds `X-API-Key` when forwarding requests. Keep the API key out of browser-visible variables. Redeploy the dashboard after changing the values.

Do not remove the existing proxy or change the dashboard's API base path. The dashboard should continue requesting same-origin `/api/backend/*` URLs.

## 6. Verify before switching over

Test the backend deployment directly first:

- `GET /` should return the basic health message.
- `GET /api/v1/dashboard/summary` without `X-API-Key` should return `401`.
- The same request with the service key should return `200` and JSON, once the database is migrated.
- Check Vercel Function logs for import, dependency, database, or timeout errors.

Then update the dashboard proxy origin and test through the live dashboard:

- Summary, transactions, cards, and scenario-run overview.
- Create a synthetic card and transaction.
- Exercise authorization, capture, settlement, and refund flows.
- Run and replay a sample scenario.
- Check browser Network requests: they should use the dashboard's `/api/backend/*` route and return JSON, not localhost URLs or Vercel HTML 404 pages.

Use synthetic data only. Never submit real card data or production payment information.

## 7. Measure performance honestly

Record at least 10 requests for each case:

1. First request after the backend has been idle (cold or resumed instance).
2. Repeated requests immediately afterwards (warm instance).
3. Dashboard requests that include database reads.

Compare median and p95 latency with the previous backend host. Test from the same browser/network and keep the Neon region constant. A Vercel deployment is not automatically faster: cold starts and cross-region database round trips can outweigh the benefit of a same-platform frontend/API setup.

Vercel Hobby is free within its published usage allowances, but those allowances are shared across projects and can be exhausted. Review the current [Hobby plan limits](https://vercel.com/docs/plans/hobby) and [Function limits](https://vercel.com/docs/functions/limitations). Hobby Functions have a maximum duration of 300 seconds. Do not assume unlimited or always-warm compute.

## Rollback

Keep the existing backend host and its database configuration intact until the Vercel backend has passed the complete verification checklist. If any test fails, restore the previous backend origin in the dashboard project's `PAYGUARD_API_ORIGIN` and redeploy the dashboard. Do not delete the previous service or database during this trial.
