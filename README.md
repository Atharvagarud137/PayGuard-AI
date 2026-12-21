# PayGuard-AI

**A Payment Integration Reliability Lab for reproducible synthetic payment failure testing.**

PayGuard-AI combines a FastAPI backend, PostgreSQL persistence, a React/TypeScript dashboard, declarative scenarios, deterministic assertions and persisted evidence. It is a software-testing simulator, not a payment processor. It does not connect to Visa, Mastercard, an acquirer, a bank or a production payment network.

> **Data boundary:** synthetic data only. Never submit or store real PANs, CVVs/CVCs, production payment credentials or production transaction data.

## Project status (21 December 2026)

The 30-day implementation roadmap is complete. The final CI gate [#182](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/50787431939) passed all three required jobs on the reviewed implementation commit. The final Day 30 documentation commits record the release-readiness decision and demonstration path; their CI run is the final documentation gate.

**Release decision: no-go for public or production deployment; go for a local synthetic-data portfolio demo.** The dashboard does not send `X-API-Key`, and no independently hosted backend, HTTPS/CORS deployment or verified Vercel staging environment exists. The local Compose stack is not a production configuration. See [release readiness](docs/RELEASE_READINESS.md).

## Capabilities

- Synthetic card and transaction lifecycle: authorization, capture, settlement and full/partial refunds.
- PostgreSQL persistence, Alembic migrations, transaction-scoped writes, selected database invariants and restricted runtime database privileges.
- Idempotency for authorization, capture, settlement and refund, including same-key replay and conflicting-payload rejection.
- Append-only audit history, integrity verification and controlled failure-stage simulation in development/test.
- Versioned declarative scenarios, deterministic runner, assertions, persisted step/assertion evidence, ordered timeline, versioned JSON reports and replay metadata.
- Webhook event/outbox persistence, delivery worker, bounded retry/backoff, ordering and synthetic HMAC signing/verification. Delivery is at-least-once, not exactly-once.
- Controlled PostgreSQL concurrency tests, scenario library, CLI, dashboard run overview and sample merchant workflow.

## Hosted free-tier demo

A deployment guide for Vercel + Render + Neon is available in [Free-tier hosted demo deployment](docs/FREE_TIER_DEPLOYMENT.md). It uses a server-side Vercel proxy so the service API key is not embedded in browser JavaScript. This remains a synthetic-data portfolio demo, not a production payment service.

## Local quick start

Requirements: Docker Desktop/Engine with Compose v2.

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open the dashboard at http://localhost:5173 and the API at http://localhost:8000. The API applies Alembic migrations on startup. See [local development setup](docs/LOCAL_DEVELOPMENT.md) and the [demo walkthrough](docs/DEMO_WALKTHROUGH.md).

The Compose stack is for local synthetic development only. Its default database password is not suitable for shared or internet-facing use. Do not expose the ports publicly.

## Verification

[CI run #182](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/50787431939) passed:

- Python Unit and API Tests.
- Dashboard End-to-End Tests.
- Dependency Security Audit.

The CI jobs also validate Python syntax, Alembic configuration and migrations, least-privilege database setup, dashboard lint/build and Playwright browser tests. The successful CI result does not prove a fresh local Compose startup or a hosted deployment. Consult the current workflow run for exact job output.

## Important limitations

- No real payment processing, card-network connectivity, acquiring or banking integration.
- No PCI DSS assessment or compliance claim.
- Shared API keys are not user identity, RBAC or tenant isolation.
- The dashboard currently does not send `X-API-Key`; it is suitable only for the keyless local development/test configuration. Never put a production API key in a browser-visible `VITE_*` variable.
- No production hosting, HTTPS deployment, managed key lifecycle, distributed rate limiting/WAF, production monitoring/alerting or verified backup/restore procedure.
- Webhook stale-`in_progress` recovery and automated dead-letter redrive remain future work.
- AI RCA and test generation are intentionally not implemented in this 30-day phase.

## Documentation

- [Product requirements](docs/PRD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [API specification](docs/API_SPEC.md)
- [Scenario domain model](docs/SCENARIO_DOMAIN_MODEL.md)
- [Test strategy](docs/TEST_STRATEGY.md)
- [Local development](docs/LOCAL_DEVELOPMENT.md)
- [Setup guide](docs/SETUP.md)
- [Demo walkthrough](docs/DEMO_WALKTHROUGH.md)
- [Release readiness and final decision](docs/RELEASE_READINESS.md)
- [30-day roadmap](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md)

## Scope

This repository is a portfolio engineering project for exploring payment-domain correctness, API reliability, PostgreSQL transaction behavior, automation and evidence-driven testing. Results apply to the tested scenarios and CI environment; they are not a blanket guarantee for all workloads or deployment topologies.
