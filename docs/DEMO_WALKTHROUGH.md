# PayGuard-AI local demo walkthrough

## Current dashboard workflow update (30 December 2026)

The Cards workflow includes card lifecycle details and a merchant-activity section. Open a card's details to inspect its transaction-derived merchant associations, including merchant status, transaction count and latest activity. A card can appear against multiple merchants because the relationship is recorded on each transaction, not permanently on the card.

The dashboard also exposes merchant management, the read-only payment scheme catalogue and scenario workflows. Use synthetic identifiers and amounts only. A passing CI E2E test verifies the tested browser workflow; it does not mean a real payment network or production merchant is connected.


This walkthrough demonstrates the synthetic reliability lab. It does not call a real merchant, processor, bank or card network.

## 1. Start the local stack

From the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The Compose stack starts PostgreSQL, applies Alembic migrations from the API container, and starts FastAPI and the Vite dashboard. Open:

- Dashboard: http://localhost:5173
- API liveness: http://localhost:8000/
- API docs in local development: http://localhost:8000/docs

The default database password is for local-only use. Change it before using the stack on a shared machine. Do not expose these ports publicly.

## 2. Run the sample merchant scenario

1. Open **Scenario Runs** in the dashboard.
2. Select **Run sample merchant**.
3. Confirm the new **Sample merchant happy path** run appears.
4. Select **Inspect evidence**.
5. Review the ordered timeline, step outcome, assertion result and JSON report.
6. Run the sample again to create another persisted run.
7. Use the CLI or API to inspect/export a terminal run if needed.

The sample adapter validates a fixed synthetic merchant identifier, a positive finite decimal amount and USD currency. It does not make an outbound network request.

## 3. Inspect the API evidence

The API base URL is `http://localhost:8000/api/v1` in the default local stack. After a run, use the run ID returned by the sample-run request:

- `GET /scenario-runs/{run_id}/evidence`
- `GET /scenario-runs/{run_id}/timeline`
- `GET /scenario-runs/{run_id}/report`

The run overview is available at `GET /dashboard/scenario-runs`.

## 4. CLI

The CLI supports `list`, `show`, `run`, `replay` and `export`. Execution and replay require an explicitly supplied local handler factory; the CLI does not silently register payment-operation handlers. For example:

```powershell
python -m app.cli --help
python -m app.cli list
```

The sample merchant handler factory is `app.sample_merchant:build_handlers`. A persisted scenario ID and version are required for the CLI `run` command. The dashboard/API sample-run endpoint is the simplest complete demonstration path.

## 5. Stop the stack

```powershell
docker compose down
```

This preserves the named PostgreSQL volume. To intentionally delete local synthetic data as well:

```powershell
docker compose down -v
```

## Safety and limitations

- Synthetic data only. Never enter real PAN, CVV/CVC, production credentials or real transaction data.
- The Compose stack is a development environment, not a production deployment.
- The dashboard currently does not send `X-API-Key`; use only the keyless local development configuration.
- Do not publish the API or dashboard to the internet.
- A passing sample scenario proves only the fixed sample contract and its assertions, not real payment integration compatibility.
