# PayGuard-AI

<p align="center">
  <strong>A deterministic payment reliability and failure-testing lab.</strong><br />
  Explore payment lifecycle correctness, idempotency, transaction safety, webhook delivery, and evidence-driven scenario testing using synthetic data.
</p>

<p align="center">
  <a href="https://github.com/Atharvagarud137/PayGuard-AI/actions/workflows/ci.yml">
    <img src="https://github.com/Atharvagarud137/PayGuard-AI/actions/workflows/ci.yml/badge.svg?branch=main" alt="PayGuard-AI CI" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL 16" />
  <img src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-6-3178C6?logo=typescript&logoColor=white" alt="TypeScript 6" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MITNC--1.0-red.svg" alt="MIT + NO CLAUDE License" /></a>
</p>

<p align="center">
  <a href="#what-it-does">Capabilities</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#run-it-locally">Quick start</a> ·
  <a href="#try-the-demo">Demo walkthrough</a> ·
  <a href="#verification">CI verification</a> ·
  <a href="#documentation">Documentation</a>
</p>

---


> **License note:** PayGuard-AI is distributed under the source-available [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE), not an OSI-approved open-source license. Third-party components and dependencies remain under their respective licenses.

## What it does

PayGuard-AI is a software-testing simulator for exploring how payment systems behave under normal operations, retries, failures, and concurrency. It combines a FastAPI service, PostgreSQL persistence, a React dashboard, and a deterministic scenario runner that records execution evidence.

It is designed around a simple principle: **payment behavior should be testable, repeatable, and explainable before anyone adds AI to the process.**

This is a portfolio reliability lab, not a payment processor. It does not connect to Visa, Mastercard, banks, acquirers, merchants, or production payment networks.

> **Synthetic data only.** Never submit real PANs, CVVs/CVCs, payment credentials, or production transaction data.

## Core capabilities

### Payment lifecycle and data integrity

- Models authorization, capture, settlement, and full or partial refunds.
- Uses Python `Decimal` for monetary values and validates lifecycle transitions.
- Persists payment state, lifecycle events, idempotency records, and audit evidence in PostgreSQL.
- Applies selected database constraints to protect monetary and relational invariants.
- Uses transaction-scoped writes so supported state changes and their associated records commit or roll back together.

### Idempotency and concurrency

- Supports idempotency keys for authorization, capture, settlement, and refund operations.
- Stores request fingerprints and original responses for matching replays.
- Rejects reuse of an idempotency key with a different request payload.
- Uses PostgreSQL advisory locks for idempotency coordination and row locks for selected payment lifecycle mutations.
- Exercises duplicate requests, competing operations, and rollback behavior through PostgreSQL-backed tests.

### Auditability and controlled failures

- Maintains an append-only audit history with sequence numbers, previous hashes, and event hashes.
- Verifies audit-chain integrity and blocks ordinary update, delete, and truncate operations.
- Supports controlled failure injection at defined stages in development and test environments.
- Applies redaction to sensitive-looking values before they are written to logs or audit metadata.

### Scenario reliability lab

- Stores versioned declarative scenario definitions and frozen run snapshots.
- Executes steps deterministically through caller-injected handlers.
- Evaluates assertions against observable results and persists step, assertion, and timeline evidence.
- Produces versioned JSON reports with replay and reproduction metadata.
- Includes a scenario library, command-line interface, and dashboard views for runs and evidence.

### Webhook delivery simulation

- Persists webhook event envelopes and delivery records through an outbox-style workflow.
- Implements bounded retry attempts, exponential backoff, ordering controls, and synthetic HMAC signing/verification.
- Records delivery outcomes and dead-letter states for inspection.
- Uses local/test receiver constraints; it is not an outbound webhook integration service.

Delivery is **at-least-once**, not exactly-once. Consumers still need idempotent handling.

## Architecture

The application is a modular monolith. The API coordinates requests and transaction boundaries, domain services own business rules, and repositories handle persistence. The dashboard communicates with the API over HTTP; it does not access PostgreSQL directly.

```mermaid
flowchart TB
    UI["React + TypeScript Dashboard"] --> API["FastAPI REST API"]
    API --> SVC["Domain Services"]
    SVC --> PAY["Payment Lifecycle"]
    SVC --> SCEN["Scenario Runner"]
    SVC --> WEB["Webhook Outbox + Worker"]
    PAY --> DB[("PostgreSQL")]
    SCEN --> ASSERT["Deterministic Assertions"]
    ASSERT --> EVID["Persisted Evidence + Reports"]
    WEB --> DB
    PAY --> DB
    EVID --> DB
    DB --> UI
```

### Main technology choices

| Layer | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, Uvicorn |
| Persistence | PostgreSQL 16, SQLAlchemy 2, psycopg 3 |
| Schema management | Alembic |
| Dashboard | React 19, TypeScript 6, Vite 8 |
| Testing | pytest, HTTPX, Playwright |
| Quality gates | GitHub Actions, pip-audit, npm audit |
| Local environment | Docker Compose |

## Run it locally

### Requirements

- Docker Desktop or Docker Engine
- Docker Compose v2

### Start the application

From the repository root:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open the local services:

| Service | Address |
|---|---|
| Dashboard | http://localhost:5173 |
| API | http://localhost:8000 |
| API documentation | http://localhost:8000/docs |

The API applies Alembic migrations during startup. The default Compose configuration is for local synthetic development only. Its default database password is not suitable for shared or internet-facing environments. Do not expose these ports publicly.

For manual setup, environment configuration, and troubleshooting, see [Local development](docs/LOCAL_DEVELOPMENT.md) and [Setup guide](docs/SETUP.md).

## Try the demo

The fastest end-to-end path is the sample merchant scenario:

1. Start the local stack and open the dashboard.
2. Navigate to **Scenario Runs**.
3. Select **Run sample merchant**.
4. Open the new **Sample merchant happy path** run.
5. Select **Inspect evidence** to review the ordered timeline, step outcomes, assertion results, and JSON report.
6. Run it again to create another persisted run and compare the evidence.

The sample merchant is a fixed, non-networked synthetic adapter. It validates its input and exercises the scenario/evidence flow; it does not contact a real merchant or payment provider.

For the full walkthrough, including API evidence endpoints and CLI commands, see [Demo walkthrough](docs/DEMO_WALKTHROUGH.md).

To stop the stack:

```powershell
docker compose down
```

This preserves the named PostgreSQL volume. To intentionally remove local synthetic data as well:

```powershell
docker compose down -v
```

## Verification

The GitHub Actions workflow runs three required jobs on pushes and pull requests:

| Required job | What it checks |
|---|---|
| Python Unit and API Tests | Python syntax, Alembic configuration, PostgreSQL migrations, restricted runtime database privileges, unit tests, and API tests |
| Dashboard End-to-End Tests | Dashboard lint and production build, service startup, database setup, and Playwright browser tests |
| Dependency Security Audit | Python dependency audit with `pip-audit` and dashboard dependency audit with `npm audit` |

The latest completed verification is [CI run #236](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/51013411758), on current `main` commit `52711287fb988277b09bb88d39fb1463c85d49f3`:

- **286** Python unit/API tests passed (1 warning).
- **11** dashboard end-to-end tests passed (2 warnings), including dashboard authorization, capture and settlement flows.
- Dashboard lint and production build passed.
- Python dependency audit found no known vulnerabilities.
- npm audit found **0 vulnerabilities**.
- Python syntax validation, Alembic configuration, migrations, and least-privilege database setup passed.

The CI badge above reflects the workflow's current status. A passing CI run verifies the tested code and environment; it does not prove a fresh local Compose startup, hosted deployment, disaster recovery, or production readiness.

## Security and deployment boundaries

PayGuard-AI includes useful application-level controls, but it is not hardened for public or production payment workloads.

- No real payment processing, card-network connectivity, acquiring, or banking integration.
- No PCI DSS assessment or compliance claim.
- No per-user identity, role-based access control, or tenant isolation.
- Shared service API keys are not user authentication.
- The Vercel routing proxy attaches the service key from server-only environment variables for the hosted dashboard path. It hides the key from browser JavaScript; it does not provide user authentication, RBAC, tenant isolation, or rate limiting.
- Keep `PAYGUARD_API_KEY` in server-side environment configuration. Never put it in a browser-visible `VITE_*` variable.
- No verified production hosting, managed key lifecycle, distributed rate limiting/WAF, production monitoring/alerting, or backup/restore procedure.
- Webhook stale-`in_progress` recovery and automated dead-letter redrive remain future work.
- AI-assisted root-cause analysis and test generation are deliberately deferred; the deterministic evidence pipeline comes first.

**Release position:** suitable for a local synthetic-data portfolio demonstration. Not approved for public or production payment use. The [release-readiness review](docs/RELEASE_READINESS.md) records the decision and known blockers.

## Documentation

| Document | What it covers |
|---|---|
| [Product requirements](docs/PRD.md) | Product scope and requirements |
| [Architecture](docs/ARCHITECTURE.md) | Components, persistence, security, and design decisions |
| [API specification](docs/API_SPEC.md) | HTTP endpoints and contracts |
| [Scenario domain model](docs/SCENARIO_DOMAIN_MODEL.md) | Scenario definitions, runs, evidence, and reports |
| [Test strategy](docs/TEST_STRATEGY.md) | Test layers and verification approach |
| [Technology stack](docs/TECH_STACK.md) | Runtime and development dependencies |
| [Local development](docs/LOCAL_DEVELOPMENT.md) | Compose workflow and troubleshooting |
| [Setup guide](docs/SETUP.md) | Configuration and setup details |
| [Demo walkthrough](docs/DEMO_WALKTHROUGH.md) | Guided synthetic demonstration |
| [Vercel FastAPI backend deployment](docs/VERCEL_BACKEND_DEPLOYMENT.md) | Current free-tier FastAPI deployment alongside the Vercel dashboard and Neon PostgreSQL |\n| [Cloud Run deployment guide](docs/FREE_TIER_DEPLOYMENT.md) | Alternative container-based hosting option |
| [Release readiness](docs/RELEASE_READINESS.md) | Deployment decision and limitations |
| [30-day reliability roadmap](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md) | Engineering milestones and acceptance evidence |

## Project scope

This project explores payment-domain correctness, API reliability, PostgreSQL transaction behavior, deterministic failure testing, automation, and persisted evidence. Its results apply to the implemented scenarios and tested environments only. They are not a guarantee of correctness for every workload, integration, or deployment topology.


## Current verification addendum (27 December 2026)

The latest verified `main` commit is `2eb24393e2023b975edbc4b68e494361f72295e2`. GitHub Actions [run #292](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/51962263791) completed successfully on that exact commit. All three required jobs passed: Python unit/API/integration tests, dashboard lint/build and browser E2E, and Python/JavaScript dependency security audits. The workflow metadata confirms successful jobs; this addendum does not state test counts that were not exposed by the inspected run metadata. This supersedes the older run #236 verification pointer above.
