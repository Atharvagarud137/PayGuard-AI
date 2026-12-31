# PayGuard-AI product requirements

## Current product status (30 December 2026)

This status note supersedes earlier milestone snapshots in this PRD.

PayGuard-AI currently provides PostgreSQL-backed synthetic payment lifecycle workflows, merchant and card management, a read-only payment scheme catalogue, deterministic scenario execution through caller-injected handlers, persisted scenario evidence/reports, webhook delivery simulation, and a React dashboard. Card detail views derive merchant activity from transaction history; cards are not permanently assigned to merchants.

The current Alembic migration head is revision **013**. The dashboard uses a same-origin API proxy path, with Vite forwarding locally and a server-side Vercel proxy attaching the API key in hosted deployments. AI-assisted RCA and AI test generation remain deferred; the application does not make AI-driven payment mutations.

Day 6 CI run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928) verified card details and transaction-derived merchant activity. Day 7 card-issuance validation was verified on implementation commit [`4af2f56`](https://github.com/Atharvagarud137/PayGuard-AI/commit/4af2f5691895c93b9d9ba9cd8e62893d0ec2ebcd) by CI [run #397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574): 363 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests passed, with lint/build and dependency audits successful. Both Vercel status checks passed; the hosted smoke test was read-only. The product remains a synthetic portfolio/reliability lab, not a payment processor or PCI-assessed system.


**Status date: 30 December 2026.**

## Product overview

PayGuard-AI is a portfolio engineering project that models a synthetic payment gateway and tests its reliability. It combines payment-domain logic, PostgreSQL persistence, API automation, browser automation and security-focused verification.

It is not a payment processor and does not connect to real card networks, banks, acquirers or production payment rails. The project must use synthetic data only. Real PAN and CVV/CVC data are out of scope and must not be submitted or stored.

## Product goals

| Goal | Status | Evidence / boundary |
|---|---|---|
| Model card and transaction lifecycle | Implemented | Authorization, capture, settlement, full/partial refund |
| Validate payment invariants | Implemented | Domain rules, SQL constraints and PostgreSQL tests |
| Durable state | Implemented | PostgreSQL repositories and Alembic migrations |
| Transaction atomicity | Implemented for tested mutation paths | Request-scoped DB transactions and rollback tests |
| Duplicate-request handling | Implemented for four mutations | PostgreSQL advisory lock, fingerprint and response replay |
| Audit traceability | Implemented | Persisted audit events, hash chain, integrity endpoint and DB mutation guards |
| API/unit automation | Implemented | Pytest |
| Browser automation | Implemented | Playwright Chromium |
| Security baseline | Implemented | Shared API keys, CORS, safe errors, redaction, request-size/header controls |
| CI and dependency checks | Implemented | Latest verified implementation run #164: 275 Python unit/API tests, 6 dashboard E2E tests, dashboard Oxlint and dependency audits passed |
| Controlled concurrency harness | Implemented in test suite | Barrier-controlled indexed workers and Event-coordinated race staging; verified in CI #145/#146 |
| AI RCA and test generation | Planned | No AI pipeline is implemented |
| Production deployment / PCI DSS compliance | Not claimed | Significant controls and independent assessment remain outside scope |

## Target audience

- QA Automation and SDET engineers.
- Backend and payment-domain engineers.
- Engineers reviewing API reliability, concurrency and database consistency.
- Recruiters and technical interviewers evaluating a portfolio project.

## In-scope functionality

### Payment simulation

- Generate synthetic card records with masked card identifiers.
- Authorize transactions, including deterministic declines.
- Capture authorized amounts.
- Settle captured transactions.
- Perform full and partial refunds.
- Inspect transaction status and lifecycle history.
- Inject deterministic technical failures in development/test environments only.

### Reliability

- Use decimal-safe money handling.
- Enforce lifecycle and amount invariants in the domain and database.
- Lock card rows for authorization balance changes.
- Lock transaction rows for capture, settlement and refund.
- Commit payment state, lifecycle events, audit records and idempotency response together on successful mutation paths.
- Replay completed responses for the same idempotency key and request; reject a different request with HTTP 409.

### Security baseline

- Require service and admin API keys outside the explicitly keyless development/test configurations.
- Keep destructive test reset disabled unless test mode and a separate reset token are configured.
- Reject wildcard CORS origins.
- Avoid echoing request values in validation errors and unexpected errors.
- Redact common payment-card and credential patterns from logs and audit fields.
- Limit request-body size and set conservative response headers.

## Non-goals

- Real card processing, acquiring, settlement networks or banking integrations.
- Storage or handling of real PAN, CVV/CVC or production cardholder data.
- PCI DSS certification or a claim of compliance.
- Full user identity, RBAC, tenant isolation or key lifecycle management.
- Production-grade rate limiting, WAF, HSM, tokenization or fraud detection.
- AI-generated decisions that approve, decline or mutate payments.

## Functional requirements and status

| Requirement | Status |
|---|---|
| Card issuance and lookup | Implemented for synthetic records; strict cardholder, network, balance and expiry validation; PAN/CVV/CVC inputs rejected |
| Authorization / capture / settlement / refund | Implemented |
| Transaction history and dashboard views | Implemented |
| Idempotency for authorization, capture, settlement and refund | Implemented |
| PostgreSQL persistence and migrations | Implemented |
| Concurrent balance/lifecycle protection | Implemented for tested paths |
| Persisted audit events and integrity verification | Implemented |
| Security and dependency regression tests | Implemented |
| AI RCA / test generation | Planned |

## Reliability acceptance criteria

The implementation should continue to demonstrate, through PostgreSQL tests:

1. Two concurrent authorizations cannot spend the same card balance twice.
2. Two captures of the same transaction cannot both apply the lifecycle transition.
3. Competing refunds cannot exceed the settled refundable amount.
4. A failed write after mutation flush rolls back the related payment state and associated records.
5. A repeated idempotency key with the same fingerprint replays the stored response.
6. A repeated key with a different fingerprint returns a conflict.
7. Concurrent duplicates create one committed mutation and one replay record in the tested scenarios.

These criteria describe tested scenarios, not a guarantee of exactly-once behavior under every failure mode.

## Security and privacy requirements

- Synthetic test data only.
- Do not add PAN/CVV fields to card-creation requests.
- Do not put secrets in source control or browser bundles.
- Production must provide explicit database and API-key configuration.
- HTTPS, secret rotation, deployment network controls and gateway rate limiting remain deployment responsibilities.
- Audit hash chaining is tamper-evident but not immutable against a database superuser.

## Verified test evidence

GitHub Actions [run #44243773973](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/44243773973), associated with commit `a7016a85cc0b7e275d10ced0ae38cd444c9d46f0`, completed successfully on 18 November 2026:

- 143 Python unit/API tests passed (1 warning).
- 6 Playwright E2E tests passed (2 warnings).
- `pip-audit` and `npm audit --audit-level=high` passed with no known vulnerabilities reported.

These are historical CI results for that commit. The documentation-only commit has its own CI run and must be checked separately.

## Roadmap

1. Finish the documentation sweep and final evidence review.
2. Resolve production dashboard credential flow without exposing secrets in browser code.
3. Add API-key rotation/revocation and external secret management.
4. Add deployment-level HTTPS, network controls and rate limiting.
5. Add metrics, tracing and structured failure artifacts.
6. Evaluate AI RCA and test suggestions after reliability/observability gaps are addressed.

No PCI DSS compliance, regulatory certification or production payment capability is claimed.


## Pivot direction: Payment Integration Reliability Lab

**Approved roadmap direction (20 November 2026; implementation not yet started):** PayGuard evolves from a mock gateway into a tool for testing integrations against controlled, repeatable payment failures. The simulator remains a test fixture/provider, not the product in isolation.

### Revised product promise
Run reproducible payment scenarios—including ambiguous outcomes, retry/idempotency, webhook delivery faults and concurrency races—then evaluate observable behavior with deterministic assertions and exportable evidence.

### Revised priority order
1. Scenario definitions, typed schema and runner.
2. Deterministic assertions, timeline and evidence records.
3. Replay and report export.
4. Stage-aware failure injection and ambiguous-outcome scenarios.
5. Durable webhook events, dispatcher, retry, ordering and replay.
6. Controlled concurrency testing and invariants.
7. CLI, sample merchant target and one-command local setup.
8. AI-assisted evidence interpretation only after a validated deterministic evidence pipeline.

### Additional scope
Scenario authoring/execution, run tracking, replay, assertions, evidence, failure injection, webhook delivery simulation and concurrency testing are intended scope. A CLI and sample merchant integration are planned usability components.

### Updated non-goals
Real payments or payment-network integration; real card data; PCI claims; production merchant payment processing; unrestricted generated code; autonomous payment decisions; microservices/Kubernetes; AI agents/RAG/embeddings during the 30-day roadmap.

### Acceptance and release policy
All features remain planned until implemented and tested. Scenario results must be deterministic where declared, reproducible from recorded metadata, and accompanied by explicit assertions and evidence. AI output, if later introduced, must distinguish observations from hypotheses and remain advisory.

See [30-day roadmap](ROADMAP_30_DAY_RELIABILITY_LAB.md) for daily tasks and gates. README must record significant milestones and CI evidence.


## Current milestone status (14 December 2026)

Days 1–23 of the 30-day reliability roadmap are complete. Day 23 delivered a reusable test-only concurrency harness with bounded synchronization, integrated into authorization, capture, refund and duplicate-idempotency race tests. CI run [#146](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49212063005) passed 264 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), and both dependency audits. Day 24 remains scheduled for 17 December and focuses on expanded idempotency races; Day 25 remains scheduled for 18 December and focuses on lifecycle races. AI remains deferred.

## Card lifecycle status projection

The Cards API and dashboard must present expired cards consistently. `EXPIRED` is derived from the expiry date and must be reported by both card-list and card-detail reads when the expiry date is before the current server-local date. Read operations must not silently mutate persisted card status. Manual assignment of `EXPIRED` is rejected, expired cards cannot be reactivated, and authorization must independently reject expired cards. The current date-level rule treats a card expiring today as valid for that date.



## Card lifecycle expiry semantics — Day 9 regression clarification

Card expiry is date-based. A card is expired only when its expiry date is earlier than the current server-local date; the expiry date itself remains valid for that date. Card list and detail reads expose the same derived EXPIRED status and do not persist that projection. Manual EXPIRED assignment remains prohibited, expired cards cannot be reactivated, and authorization independently enforces ACTIVE status and expiry. Day 9 adds API regression coverage for list-read nonmutation and the expiry-today boundary. Implementation commit: `0ed4fd898b07dd9d871d114c42cbf32fa4ad3a60`; exact-HEAD CI is pending.


## Day 12 payment-scheme integration decision (31 December 2026)

The six synthetic payment-scheme profiles remain a read-only catalogue. They do not define card or merchant eligibility, do not influence payment execution, and do not establish network support. Catalogue transaction labels are descriptive and are not mapped to authorization, capture, settlement, refund, reversal or authorization-hold operations.

No scheme selection workflow, merchant-scheme relationship, transaction scheme reference, compatibility validation, routing or live network adapter is approved in this milestone. A future proposal must specify deterministic selection, compatibility dimensions, lifecycle behavior, operation semantics, rejection contract, atomicity/idempotency, evidence/replay and test coverage before implementation. See [Payment Scheme Integration Requirements](PAYMENT_SCHEME_INTEGRATION_REQUIREMENTS.md).

Day 12 changes documentation only; no runtime capability or migration is claimed.
