# PayGuard-AI

## Documentation and verification update (30 December 2026)

Day 7 card-issuance validation was implemented in commit [`4af2f56`](https://github.com/Atharvagarud137/PayGuard-AI/commit/4af2f5691895c93b9d9ba9cd8e62893d0ec2ebcd) and passed [GitHub Actions run #397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574): 363 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests (399 total). Dashboard lint/build and both dependency audits passed. Both Vercel deployment status checks succeeded for that implementation commit. A read-only hosted smoke test confirmed the dashboard and issue form validation attributes; it did not submit a card or verify hosted write persistence. Deployment status is not a substitute for full hosted workflow acceptance testing.


<p align="center">
  <strong>Test payment reliability. Understand failures. Trust the evidence.</strong><br />
  A synthetic payment reliability and testing platform for exploring transaction lifecycles, failure handling, concurrency, and repeatable scenario execution.
</p>

<p align="center">
  <a href="https://pay-guard-ai-livid.vercel.app/"><strong>Open Dashboard Demo</strong></a> ·
  <a href="https://github.com/Atharvagarud137/PayGuard-AI">View Source</a> ·
  <a href="docs/DEMO_WALKTHROUGH.md">Demo Walkthrough</a>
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

---

## Payment systems are easy to demo when everything goes right

The interesting engineering starts when requests are repeated, operations race, a payment stops halfway through its lifecycle, or a downstream action fails.

PayGuard-AI is a controlled environment for exploring those behaviours. It combines a payment API, PostgreSQL-backed state, a web dashboard, deterministic test scenarios, and persisted execution evidence. Engineers can create synthetic transactions, exercise their lifecycle, inspect outcomes, and test reliability rules without connecting to a real payment network.

**The goal:** make payment behaviour observable, repeatable, and testable before relying on it.

> **Scope:** PayGuard-AI is a portfolio engineering and testing platform, not a payment processor. It does not connect to Visa, Mastercard, banks, acquirers, or production merchant systems. Use synthetic data only. Never enter real PANs, CVVs/CVCs, payment credentials, or production transaction data.

## Explore the platform

### Payment lifecycle management

Model the core stages of a payment and inspect how state changes are recorded.

- Authorize synthetic card payments.
- Capture authorized amounts, including supported partial captures.
- Settle captured transactions.
- Issue full and partial refunds.
- Inspect transaction status, amounts, and lifecycle history.
- Manage synthetic cards and merchant records through the dashboard, inspect card lifecycle details, and review merchant activity derived from each card's transaction history. Cards are not permanently assigned to a single merchant.

### Reliability and failure testing

Exercise conditions that are easy to miss in a happy-path-only test suite.

- Idempotency keys and replay handling for supported payment operations.
- Request fingerprinting and rejection of conflicting key reuse.
- PostgreSQL advisory locks for idempotency coordination.
- Row-level locking for selected lifecycle mutations.
- Controlled failure injection in development and test environments.
- Tests for duplicate requests, competing operations, and rollback behaviour.

### Auditability and evidence

Make execution outcomes inspectable rather than relying on a success message alone.

- Append-only audit history with sequence numbers and hash links.
- Audit-chain integrity verification.
- Persisted transaction lifecycle events.
- Versioned scenario definitions and frozen run snapshots.
- Step results, assertion outcomes, timelines, and JSON reports.
- Replay and reproduction metadata for scenario runs.

### Scenario reliability lab

Define repeatable workflows and inspect what happened at each step.

- Store declarative scenario definitions.
- Execute scenarios deterministically through caller-injected handlers.
- Evaluate assertions against observable results.
- Persist run evidence and generate versioned reports.
- Explore the scenario library and run history through the dashboard and CLI.

### Webhook delivery simulation

Explore event delivery behaviour in a bounded local/test environment.

- Persist event envelopes and delivery records through an outbox-style workflow.
- Apply bounded retries and exponential backoff.
- Record delivery outcomes and dead-letter states.
- Use synthetic HMAC signing and verification.

Delivery is **at-least-once**, not exactly-once. Consumers still need idempotent handling. This is not a general-purpose outbound webhook integration service.

## See it in action

The hosted dashboard is available as a portfolio demonstration:

**[Open the PayGuard-AI dashboard](https://pay-guard-ai-livid.vercel.app/)**

A useful first walkthrough:

1. Open the dashboard and inspect the Overview.
2. Visit **Cards** and review or issue a synthetic card.
3. Visit **Merchants** to create or update a synthetic merchant record.
4. Open **Transactions** and authorize a payment using an active synthetic card.
5. Leave a transaction at `AUTHORIZED` to inspect a pending lifecycle state, or capture and settle it to complete the payment.
6. Authorize an amount greater than the synthetic card balance to exercise the insufficient-funds decline path.
7. Visit **Scenario Runs** to execute the sample merchant scenario and inspect its evidence.

The hosted instance is a demonstration environment, not a public production sandbox. Availability and persisted demo data may change.

For a detailed guided walkthrough, API evidence endpoints, and CLI examples, see [Demo walkthrough](docs/DEMO_WALKTHROUGH.md).

## How it is built

PayGuard-AI uses a modular-monolith architecture. The API coordinates requests and transaction boundaries, domain services own business rules, and repositories handle persistence. The dashboard communicates with the API over HTTP and does not access PostgreSQL directly.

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
```

### Technology stack

| Area | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, Uvicorn |
| Persistence | PostgreSQL 16, SQLAlchemy 2, psycopg 3 |
| Schema management | Alembic |
| Dashboard | React 19, TypeScript 6, Vite 8 |
| Testing | pytest, HTTPX, Playwright |
| Quality and security checks | GitHub Actions, pip-audit, npm audit |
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

The API applies Alembic migrations during startup. The default Compose configuration is intended for local synthetic development only. Its default database password is not suitable for shared or internet-facing environments. Do not expose these ports publicly.

For manual setup, environment configuration, and troubleshooting, see [Local development](docs/LOCAL_DEVELOPMENT.md) and [Setup guide](docs/SETUP.md).

To stop the stack:

```powershell
docker compose down
```

This preserves the named PostgreSQL volume. To intentionally remove local synthetic data as well:

```powershell
docker compose down -v
```

## Engineering quality and verification

The GitHub Actions workflow runs three required jobs on pushes and pull requests:

| CI job | What it checks |
|---|---|
| Python Unit and API Tests | Python syntax, Alembic configuration, PostgreSQL migrations, restricted runtime database privileges, unit tests, and API tests |
| Dashboard End-to-End Tests | Dashboard lint and production build, service startup, database setup, and Playwright browser tests |
| Dependency Security Audit | Python dependency audit with `pip-audit` and dashboard dependency audit with `npm audit` |

Day 7 implementation commit [`4af2f56`](https://github.com/Atharvagarud137/PayGuard-AI/commit/4af2f5691895c93b9d9ba9cd8e62893d0ec2ebcd) passed all three required CI jobs in [run #397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574). The detailed counts were 363 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests; dashboard lint/build and Python/npm dependency audits passed.

The CI badge above reflects the workflow's current status. A passing CI run verifies the tested code and environment; it does not prove production readiness, disaster recovery, or correctness for every possible workload and deployment topology.

## Security, limitations, and responsible use

PayGuard-AI includes application-level reliability and security controls, but it is **not hardened for public or production payment workloads**.

- No real payment processing, card-network connectivity, acquiring, or banking integration.
- No PCI DSS assessment or compliance claim.
- No per-user identity, role-based access control, or tenant isolation.
- Shared service API keys are not user authentication.
- The hosted Vercel routing proxy attaches a service key from server-side environment variables. This keeps the key out of browser JavaScript; it does not provide user authentication, RBAC, tenant isolation, or rate limiting.
- Keep `PAYGUARD_API_KEY` in server-side environment configuration. Never put it in a browser-visible `VITE_*` variable.
- Production-grade monitoring and alerting, distributed rate limiting/WAF, managed key lifecycle, and a verified backup/restore procedure are not established.
- Webhook stale-`in_progress` recovery and automated dead-letter redrive remain future work.
- AI-assisted root-cause analysis and test generation are planned, not currently implemented.

**Release position:** suitable for a local synthetic-data portfolio demonstration. Not approved for public or production payment use. See the [release-readiness review](docs/RELEASE_READINESS.md) for the recorded decision and known blockers.

## Roadmap

The consolidated [ROADMAP.md](ROADMAP.md) is the primary living plan, including completed milestones, current engineering priorities, release gates and the LinkedIn build-in-public schedule. The [30-day reliability roadmap](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md) remains available as the historical day-by-day record, while the [Days 1–8 coverage audit](docs/ROADMAP_DAYS_01_08_COVERAGE_AUDIT.md) records later dashboard and payment-domain follow-ups.

The project is being developed incrementally, with current work focused on completing core payment-domain workflows, strengthening persistence and security, expanding deterministic scenario coverage, and improving evidence and observability.

AI-assisted root-cause analysis and test generation are later-stage goals. The deterministic execution and evidence foundation comes first. The repository's [roadmap documentation](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md) contains an earlier engineering plan and may not reflect the latest active development schedule.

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
| [Setup guide](docs/SETUP.md) | Configuration and setup |
| [Demo walkthrough](docs/DEMO_WALKTHROUGH.md) | Guided synthetic demonstration |
| [Vercel backend deployment](docs/VERCEL_BACKEND_DEPLOYMENT.md) | FastAPI deployment alongside the dashboard and Neon PostgreSQL |
| [Cloud Run deployment guide](docs/FREE_TIER_DEPLOYMENT.md) | Alternative container-based hosting |
| [Release readiness](docs/RELEASE_READINESS.md) | Deployment decision and limitations |

## Project scope

PayGuard-AI is an engineering project for exploring payment-domain correctness, API reliability, PostgreSQL transaction behaviour, deterministic failure testing, automation, and persisted evidence. Its results apply only to implemented scenarios and tested environments. They are not a guarantee of correctness for every workload, integration, or deployment topology.

---

<p align="center">
  <strong>Built to make payment behaviour easier to test, inspect, and reason about.</strong><br />
  <sub>Synthetic data only · Not a production payment processor</sub>
</p>

> **License:** PayGuard-AI is distributed under the source-available [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE), which is not an OSI-approved open-source license. Third-party components and dependencies remain under their respective licenses.

## Day 8 card lifecycle update (30 December 2026)

Card-list and card-detail reads now derive `EXPIRED` consistently from the expiry date. The projection is read-only and does not mutate PostgreSQL during GET requests. Manual EXPIRED status remains prohibited, expired cards cannot be reactivated, and authorization independently checks expiry. New API regression tests cover list/detail consistency and read-side non-mutation. Day 8 exact-commit CI verification passed in run [#413](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52805500525), with both Vercel checks successful. Day 9 adds regression tests for read-only list expiry projection and the expiry-today boundary; exact-HEAD CI for Day 9 is pending.

The card lifecycle E2E regression also verifies the dashboard's ACTIVE → INACTIVE → ACTIVE status flow. Card management endpoints remain protected by the service API key, and the UI exposes masked identifiers only. The Day 8 lifecycle changes passed exact-commit CI run [#413](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52805500525), including all three required jobs; both Vercel checks succeeded for that exact commit.



## Day 9 card lifecycle regression update

The card expiry contract is explicitly tested at its boundary: a card expiring today remains ACTIVE in list and detail responses, while an expired card stored as INACTIVE is presented as EXPIRED by the list endpoint without mutating the persisted status. Existing protections remain unchanged: manual EXPIRED assignment is rejected, expired cards cannot be reactivated, card routes require the service API key, and identifiers shown in the dashboard are masked. Day 9 test commit: `0ed4fd898b07dd9d871d114c42cbf32fa4ad3a60`. CI verification for the final Day 9 HEAD is pending.
