# Free-tier hosted demo deployment

This guide deploys the dashboard to Vercel, the FastAPI API to Render, and PostgreSQL to Neon. It is intended only for a portfolio demonstration with synthetic data. Free services may sleep, restart, or have provider-specific limits. This is not a production payment service.

## 1. Create the Neon database

1. Create a Neon project and database in a region reasonably close to the Render region you will select. Keep the project on the free plan.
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

If your Neon database is not named `neondb`, substitute its actual database name. The Neon project owner remains the migration role; do not use its URL as the runtime `DATABASE_URL`.

3. Copy the Neon owner connection string for migrations and the `payguard_app` connection string for runtime. Convert each URL scheme from `postgresql://` to `postgresql+psycopg://` and retain SSL settings such as `sslmode=require`. Do not paste either URL into GitHub or chat.

## 2. Deploy the API on Render

Create a **Web Service** from this repository:

- Branch: `main`
- Root Directory: leave blank
- Runtime: Python 3
- Build Command: `pip install -r requirements.txt`
- Start Command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Instance: Free

Set these environment variables in Render. Use Render's secret value fields for all credentials:

| Variable | Value |
|---|---|
| `PAYGUARD_ENV` | `production` |
| `DATABASE_URL` | Neon URL for the restricted `payguard_app` role |
| `PAYGUARD_MIGRATION_DATABASE_URL` | Neon project-owner URL, used only by the Alembic startup command |
| `PAYGUARD_API_KEY` | Random secret of at least 32 characters |
| `PAYGUARD_ADMIN_API_KEY` | A different random secret of at least 32 characters |
| `PAYGUARD_CORS_ORIGINS` | Leave unset; the Vercel server-side proxy calls the API server-to-server |

Do not set `PAYGUARD_ENABLE_TEST_ENDPOINTS` or `PAYGUARD_TEST_RESET_TOKEN`. Do not expose the admin key to Vercel or the browser.

After deployment, copy the Render HTTPS service origin, for example `https://your-service.onrender.com`. Check its root URL. A successful root response confirms process liveness only, not database readiness; verify an authenticated API route through the dashboard after the frontend is configured.

## 3. Configure the Vercel dashboard

The Vercel project should use this same GitHub repository with **Root Directory = `dashboard`**. Use the default Vite build settings:

- Build Command: `npm run build`
- Output Directory: `dist`
- Install Command: `npm install`

Add these environment variables to the Vercel Production environment (and Preview only if you intentionally want preview deployments to access the same demo backend):

| Variable | Value |
|---|---|
| `PAYGUARD_API_ORIGIN` | Render HTTPS service origin, without an API path |
| `PAYGUARD_API_KEY` | The same service key configured on Render |

These are server-side variables used by the Vercel Routing Middleware in `dashboard/proxy.ts`, configured by `dashboard/vercel.json`. Do not prefix them with `VITE_`; Vite variables are bundled into browser code. Redeploy the Vercel project after adding or changing them.

The dashboard now calls the same-origin Vercel Routing Middleware at `/api/backend/*`. The middleware is explicitly matched by `dashboard/vercel.json`, attaches `X-API-Key` server-side, and forwards only GET/POST requests. This uses Vercel Routing Middleware because filesystem catch-all API functions are not supported for this non-Next.js Vite project. The browser never receives the service key. The API key still grants broad service access, so this is a shared demo credential, not user authentication or tenant isolation.

## 4. Verify the deployment

1. Open the Vercel production URL and confirm there are no requests to `127.0.0.1` or `localhost:8000` in browser developer tools.
2. Confirm dashboard summary, transactions, cards and scenario-run endpoints return responses instead of 401/502/503 errors.
3. Use only synthetic cards and transactions. Exercise a harmless read first, then a synthetic transaction lifecycle and a scenario run.
4. Inspect Render logs for migration completion and startup errors. Do not publish logs containing connection strings or credentials.
5. Test a cold start after the Render free instance has slept. The first request may be slow; retry once if the service is waking.
6. Capture screenshots only after the dashboard has loaded real API responses. Label the deployment as a free-tier demo and do not imply production readiness.

## 5. Important limitations

- Render free web services can spin down when idle; cold starts and temporary unavailability are expected.
- Provider free-plan limits, retention and availability can change. Confirm current Neon and Render plan terms in their dashboards.
- A single Render instance and free Neon database are not highly available. No uptime, backup/restore or disaster-recovery guarantee is made here.
- The API's shared service key is not end-user authentication. Do not expose this demo to untrusted users or use real payment/card data.
- The migration URL has schema-owner privileges. Keep it only in Render's secret environment and never use it as the runtime URL.
- The Vercel proxy is a thin credential-hiding layer, not a full BFF, rate limiter, identity system or abuse-prevention service.
