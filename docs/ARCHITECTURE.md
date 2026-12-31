# PayGuard-AI architecture

## Current implementation status (30 December 2026)

This section supersedes older status snapshots where they conflict with the current repository.

- The API uses PostgreSQL repositories with Alembic migrations through revision **013, transaction lifecycle integrity**. CI runs migrations against isolated PostgreSQL 16 services.
- The dashboard uses the same-origin `/api/backend/*` path in local Vite development and hosted Vercel. Local Vite proxies this path to FastAPI; the hosted Vercel proxy attaches the service key from server-side environment variables.
- The dashboard includes Overview, Transactions, Cards, Merchants, Payment Schemes and scenario workflows. Card details show merchant activity derived from the card's transaction history. This is a transaction-level association, not permanent card ownership.
- Authorization failure simulation supports `PRE_MUTATION`, `PRE_COMMIT` and `POST_COMMIT_RESPONSE_LOSS` within the controlled development/test contract. A synthetic HTTP 504 is not proof of a real network disconnect or process crash.
- Implementation commit `f771cb6d990e64b031f96cb43a020b0a1552b208` passed CI run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928): 356 Python unit/API tests, 20 PostgreSQL integration tests and 15 Playwright E2E tests (391 total), plus lint, build and dependency audits. Documentation commit `3ff4b2edd6cc21343d32668e7deaa7a986c111e9` passed all three jobs in [run #383](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686301083).
- Both Vercel deployment status checks succeeded for `3ff4b2e`. This is deployment-status evidence, not a substitute for a full hosted payment lifecycle acceptance test.

The system remains a synthetic reliability lab, not a payment processor. No PCI DSS or production-readiness claim is made.


**Status date: 15 December 2026.** This document reflects the current PostgreSQL implementation, least-privilege database role split, scenario/evidence subsystem, webhook outbox/worker/retry/ordering/signature controls, and Day 23 test-only concurrency harness, action-specific scenario parameter contracts, and authorization PRE_MUTATION/PRE_COMMIT/POST_COMMIT_RESPONSE_LOSS fault stages. AI workflows, production deployment hardening and distributed operations remain future work.

## System boundary

PayGuard-AI is a synthetic payment gateway and reliability-testing platform. It is not a processor, acquirer, issuer, card-network integration or production payment application. Card identifiers are generated/masked for test use. Real PAN and CVV/CVC data must never be submitted.

## Runtime architecture

```text
React + TypeScript dashboard
          |
          | HTTP / JSON
          v
FastAPI application
  - request validation
  - service/admin API-key checks
  - idempotency orchestration
  - error mapping
  - security middleware
          |
          v
PaymentService + transaction state machine
          |
          +---- PostgresCardRepository
          +---- PostgresTransactionRepository
          +---- PostgresAuditRepository
          +---- PostgresIdempotencyRepository
                         |
                         v
                     PostgreSQL
```

The backend is a modular monolith. The HTTP layer coordinates requests and transactions; payment rules live in the service/domain layer; repositories translate domain objects to PostgreSQL models. The dashboard calls the HTTP API and does not access the database directly.

## Database role separation

Schema migrations use the explicitly configured `PAYGUARD_MIGRATION_DATABASE_URL` and the `payguard_migrator` role. The runtime/API process uses `DATABASE_URL` and the restricted `payguard_app` role. The runtime role is not the table owner and does not receive schema CREATE, audit UPDATE/DELETE/TRUNCATE or trigger-management privileges. Test fixtures no longer create or drop schema objects; schema setup is a separate migration step. This separation reduces the privileges available to the application process but does not protect against the migration owner or PostgreSQL superuser.

## Persistence model

SQLAlchemy models and Alembic migrations define PostgreSQL tables for:

- Cards and their synthetic masked identifiers.
- Transactions and their monetary lifecycle fields.
- Transaction lifecycle events.
- Audit events and the audit hash chain.
- Idempotency records containing a key, request fingerprint and serialized response.
- Webhook event envelopes and per-destination delivery records.

Database constraints enforce selected invariants such as non-negative amounts and captured/settled/refunded totals not exceeding their parent amounts. These checks complement domain validation; they do not replace it.

The application uses a request-scoped SQLAlchemy session. Repositories flush but do not commit. The API handler owns commit/rollback so a successful mutation can persist its financial state, lifecycle event, audit record and idempotency response in one transaction. Failure paths roll back the financial mutation before recording a separate failure audit event where the route supports it.

## Concurrency controls

- Authorization obtains a PostgreSQL row lock on the card before checking and changing its balance.
- Capture, settlement and refund obtain a row lock on the transaction before lifecycle read-modify-write operations.
- Locks remain held until the surrounding transaction commits or rolls back.
- Tests exercise concurrent authorization against one card, duplicate capture and competing refunds using independent PostgreSQL sessions.

The test results establish those scenarios under the tested PostgreSQL setup. They are not a blanket guarantee for every multi-step workflow, infrastructure failure, isolation configuration or deployment topology.

## Idempotency

The API supports optional `Idempotency-Key` headers on authorization, capture, settlement and refund.

For a supplied key:

1. The repository obtains a transaction-scoped PostgreSQL advisory lock derived from the key.
2. The handler looks up an existing completed record.
3. A matching request fingerprint returns the original stored response.
4. A different fingerprint returns HTTP 409.
5. If no record exists, the mutation executes and its response is stored in the same database transaction.
6. Commit or rollback releases the advisory lock.

A unique database constraint remains a second safeguard against duplicate records. The key is optional; calls without one retain non-idempotent behavior. The implementation does not claim universal exactly-once delivery across every possible client/network/database failure.

## Audit design

Audit inserts are serialized using a transaction-scoped advisory lock. Each row stores a sequence number, previous hash and event hash calculated from canonical event fields. The admin-protected integrity endpoint checks sequence continuity and hashes.

Database triggers reject UPDATE, DELETE and TRUNCATE operations. Audit rows retain their original transaction identifier as historical context but have no foreign key that would rewrite or cascade-delete them when synthetic transactions are reset. The test reset route preserves append-only history while clearing synthetic payment data. No caller-settable PostgreSQL setting grants an audit-delete exception. This design is tamper-evident against ordinary application operations, not immutable against a database owner/superuser who can disable triggers or rewrite the chain. There is no external signed anchor, WORM storage or independent audit export.

AuditService accepts explicit operational fields rather than arbitrary request bodies and applies redaction before persistence. Audit routes require the admin key outside isolated tests.

## Security controls implemented

- `PAYGUARD_ENV` supports `development`, `test` and `production`; the default is `production`.
- Production requires an explicit database URL and separate service/admin API keys, each at least 32 characters.
- Business and dashboard API routes require `X-API-Key`; audit routes require `X-Admin-API-Key`.
- Key comparisons use constant-time comparison.
- CORS uses explicit origins; wildcard origins are rejected.
- FastAPI docs/OpenAPI and failure simulation are disabled in production.
- The destructive test-reset route is not registered by default and can only be enabled in test mode with a separate token.
- Request bodies are limited to 64 KiB by default, configurable within 1 KiB–1 MiB.
- Validation errors omit submitted values; unexpected errors return generic details.
- Security headers and API `Cache-Control: no-store` are added.
- Log messages and audit fields are passed through sensitive-value redaction.

## Known security and deployment gaps

There is no per-user identity, RBAC, tenant isolation, key rotation/revocation workflow, built-in rate limiter, external secret manager, metrics/tracing stack or automated incident response. HTTPS and gateway/reverse-proxy rate limiting must be supplied by deployment infrastructure.

The dashboard uses a same-origin Vercel server-side proxy for hosted deployments. The proxy attaches the service API key from server-only environment variables; never expose it through a browser-visible `VITE_*` variable. The proxy is a thin credential-hiding layer, not user authentication, RBAC, tenant isolation or rate limiting.

The root endpoint is a basic liveness response, not a database readiness check.

## Test architecture and verified evidence

The test suite includes unit, API/PostgreSQL integration, concurrency, rollback, security/redaction, audit-integrity and Playwright browser tests. CI run [#39](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/43557859045) on 14 November 2026 recorded:

- Python unit/API: 143 passed, 1 warning.
- Playwright Chromium E2E: 6 passed, 2 warnings.
- Python and JavaScript dependency audits: passed; no known vulnerabilities reported.

The CI workflow uses separate PostgreSQL services for the Python/API and E2E jobs. Test fixtures verify that the schema is already migrated and use the restricted runtime role; they do not create or drop schema tables. Migration-owner operations are separated from runtime test execution.

## Planned architecture

- Production-safe dashboard authentication/configuration.
- API-key rotation and external secret management.
- Gateway-level rate limiting and deployment network controls.
- Structured failure artifacts, metrics and distributed tracing.
- AI root-cause analysis and test-case suggestions, only after the deterministic foundation is sufficient.

No PCI DSS compliance or production payment capability is claimed.


## Target architecture: reliability scenario lab

The existing modular monolith and PostgreSQL foundation remain. The pivot introduces a scenario execution subsystem rather than a rewrite or service split. Day 8 adds persisted step/assertion results and a structured append-only timeline, linked by run UUID and stored atomically with run finalization. Scalar evidence rejects common PAN/CVV/CVC, card-number, raw-request/response and credential/secret key names; this key-name guard is not a data-classification or PCI control. The runner remains caller-injected; evidence storage does not itself perform payment operations. CI run [#99](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45935233245) verified the Day 8 increment with 187 Python/unit/API tests, 6 dashboard E2E tests and dependency audits passing.

```text
Scenario Definition -> Scenario Runner -> Execution Engine
                                          |
                 +------------------------+-------------------------+
                 |                        |                       |
          Simulated Provider        Failure Injector        Concurrency Harness
                 |                        |                       |
                 +------------------------+-------------------------+
                                          |
                                    PostgreSQL evidence
                                          |
                 +------------------------+-------------------------+
                 |                        |                       |
             Assertion Engine        Timeline/Artifacts       Webhook Worker
                 |                        |                       |
                 +------------------------+-------------------------+
                                          |
                                  Report/Replay/CLI
                                          |
                            Future advisory AI analysis
```

### Scenario-lab boundaries
- **Scenario schema:** typed, validated definitions; no arbitrary user code execution.
- **Runner:** orchestration, lifecycle and recorded execution metadata.
- **Execution engine:** deterministic step execution and controlled synchronization.
- **Failure injector:** stage-specific faults (for example, response loss after commit), scoped to a run/step.
- **Assertion engine:** deterministic assertions against observable results and evidence.
- **Evidence:** run ID, scenario/version, step sequence, timestamps, request/operation identifiers, observed state, assertion outcomes and sanitized metadata.
- **Webhook subsystem:** durable event/outbox record and worker, delivery attempt tracking, bounded retries and dead-letter state.
- **Concurrency harness:** implemented as a test-only barrier-controlled indexed worker runner with bounded synchronization and Event-coordinated staged races. It is used by API tests for authorization, capture, refund and duplicate-idempotency races; it does not alter production payment locking or transaction behavior.
- **Reports/replay:** machine-readable result format, reproduction metadata and export.
- **AI:** future advisory consumer of structured evidence; no direct control of payment mutations or runner execution.

### Persistence and consistency considerations
Scenario definitions/versions, run state, step results, assertions, timelines and report artifacts are persisted through PostgreSQL migrations and repositories. Payment state changes and corresponding simulated webhook/outbox events commit atomically for supported mutation paths. Webhook delivery uses durable state, bounded retries, ordering controls and HMAC signatures. Stale in-progress delivery recovery and automated replay/redrive remain future work.

### Design constraints
Keep a modular monolith; do not introduce microservices, Kubernetes or a distributed broker without demonstrated need. Keep synthetic data. Do not claim universal exactly-once processing. Record reproducibility parameters and distinguish deterministic from nondeterministic inputs.


## Day 4 storage decision (23 November 2026)

The scenario storage design is accepted for incremental implementation. [ADR-001](ADR-001-scenario-storage.md) specifies versioned immutable definitions, frozen run snapshots, relational status/identifier fields with JSONB payloads, planned step/assertion/event evidence tables, query indexes, restrictive retention/deletion behavior and explicit payment-versus-run-evidence transaction boundaries. Day 4 is documentation-only; Day 5 will implement the scheduled initial definition/run persistence slice. No schema or migration was added here.


## Day 5 scenario persistence implementation

The initial persistence increment introduces `scenario_definitions` and `scenario_runs`. Definitions are insert-only, keyed by logical scenario ID and version, and stored with canonical JSON SHA-256 digests and bounded to 64 KiB. Decimal values use a reserved tag in the canonical payload to preserve their type without converting ordinary numeric strings; both definition storage and run snapshot creation must use the same serializer. Runs reference the exact definition version through a restrictive composite foreign key and also retain a frozen JSONB snapshot with its own digest. Queryable run fields include status, lifecycle timestamps and failure reason.

The runtime role may select/insert definitions and runs. Definitions cannot be updated or deleted by the runtime role. Run lifecycle columns are granted update access individually; run identifiers and frozen snapshot fields remain read-only to that role. The migration-owner/runtime-role boundary is retained. This increment does not implement lifecycle-transition orchestration, result/event persistence or a runner.
\n\n## Scenario runner skeleton (Day 6)\n\nThe runner is an orchestration skeleton with no default payment action implementations. Callers inject handlers. Steps execute in declared order; scalar outputs are validated by the existing result model; failed steps skip their dependents and independent steps continue. Assertion evaluation/finalization remains Day 7 scope; results stay RUNNING and are not reported as passing. Handler exceptions are reduced to type plus generic message to avoid persisting arbitrary exception content.\n

## Day 9 report artifact (verified)

The report layer maps terminal persisted evidence to the schema-version-1 JSON contract. It includes the frozen scenario snapshot digest, storage schema version, scenario/run metadata, ordered step/assertion evidence and timeline, plus counts and duration. Schema version 1 is available from the API's JSON Schema endpoint. Report generation is read-only and does not rerun handlers or make payment observations. The report preserves decimal values as JSON strings to avoid precision loss. Synthetic data only.


Day 9 CI verification: run [#101](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46103670172) passed the Python/API, dashboard E2E and dependency-security jobs. The report tests cover successful/failed summary generation, read-only report retrieval, pending/missing run responses and schema versioning. No local execution was performed.

## Day 10 replay boundary (CI verified run #105)

Replay creation copies a terminal run's immutable scenario snapshot into a new pending run and records a source-run ID. The source run must have persisted terminal evidence. A self-FK prevents source deletion while replay lineage exists. The caller-injected replay helper re-executes the pending snapshot through the deterministic runner; the API does not register live handlers or run payment operations. Reproducibility is measured only for fixed handlers and clock, excluding run-specific IDs and timestamps. CI #105 passed all three jobs; no local tests were run.


## Day 11 stage-aware failure-injection design

[ADR-002](ADR-002-stage-aware-failure-injection.md) accepts a deliberately small, stage-aware fault contract for implementation beginning Day 12. The initial target is synthetic authorization: `PRE_MUTATION` fails before the payment mutation, `PRE_COMMIT` rolls back all staged payment/audit/idempotency writes, and `POST_COMMIT_RESPONSE_LOSS` returns a deterministic 504 ambiguity surrogate only after payment state, audit and idempotency response are committed together. The post-commit scenario requires a non-empty idempotency key. Unknown or unsupported injection values must be rejected rather than silently ignored. Failure simulation remains restricted to development/test. The 504 is an ambiguity surrogate, not a real socket disconnect or crash. The legacy header checks in `main.py` remain pre-processing-only until the planned implementation replaces them.


## Webhook event and delivery model (Day 17; CI verified run #121)

The webhook domain model is deliberately separate from the existing transaction lifecycle and audit records. `WebhookEvent` defines a versioned, typed event envelope with a stable UUID, supported payment event type, aggregate identity, occurrence timestamp, optional correlation ID and a JSON-object payload. Payloads are limited to 32 KiB and reject non-JSON/non-finite values and nested field names associated with PAN, CVV/CVC, credentials, secrets or raw request/response bodies. This key-name validation is a guardrail, not a data-loss-prevention guarantee; only synthetic data is permitted.

PostgreSQL migration `009_webhook_event_model` creates `webhook_events` and `webhook_deliveries`. Event records are immutable to the runtime role (SELECT/INSERT only). Delivery records are unique for each event/destination pair and store state, attempt count, timestamps and a bounded last-error field. Runtime updates are restricted to delivery status, attempt count, timestamps and error metadata; runtime DELETE is denied. Database checks enforce the supported states and consistent timestamp/attempt metadata.

Delivery states are `pending`, `in_progress`, `delivered`, `retryable` and `dead_letter`. The typed domain record validates allowed transitions and increments the attempt count on entry to `in_progress`. This is a model-level transition contract; persistence orchestration and worker execution are later increments.

**Not implemented on Day 17:** transactional outbox integration with payment writes, delivery worker, HTTP receiver, retry/backoff scheduling, endpoint configuration, signing, replay or webhook routes. Day 18 introduces the atomic outbox. CI run [#121](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/47607442531) passed all three jobs: 221 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), dependency audits passed. Local tests and migration execution were not performed.


## Day 23 concurrency verification update (14 December 2026)

The test suite now uses `tests/concurrency.py` as a reusable, test-only barrier-controlled runner. It starts indexed workers behind a shared gate, enforces bounded synchronization/result waits, returns results in worker-index order and supports an optional caller-thread callback for Event-coordinated race staging. Authorization, capture and refund lifecycle races plus concurrent duplicate idempotency requests use the harness. It does not change production transaction boundaries, row locks or advisory-lock semantics. Implementation CI [#145](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49211869523) passed 264 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings) and dependency audits. Documentation commit CI [#146](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49212063005) passed the same gates.


## Current-head verification addendum (27 December 2026)

This architecture was rechecked as part of the Day 1–8 repository audit against `main` HEAD `2eb24393e2023b975edbc4b68e494361f72295e2`. CI [run #292](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/51962263791) passed all three required jobs, including Python/API/integration tests, dashboard lint/build and E2E, and dependency audits. The scenario runner remains a deterministic injected-handler component and does not grant scenario definitions arbitrary code execution.


## Day 11 payment-scheme integration boundary audit (31 December 2026)

The payment-scheme catalogue is intentionally isolated from the payment execution path. PaymentSchemeDB is a read-only descriptive registry exposed through scheme list/detail routes. Cards and transactions do not hold a scheme foreign key; cards retain their own network attribute, and transactions do not reference a scheme profile. The payment service does not read the catalogue or enforce configuration.transaction_types during authorization, capture, settlement or refund.

Consequently, the catalogue currently supports inspection of six synthetic Visa/Mastercard/RuPay debit/credit profiles only. It does not provide scheme selection, payment eligibility, network routing, issuer/acquirer behavior, certification or live network integration. No merchant-to-scheme relationship exists or is implied. The merchant identifier remains transaction-level context, not a scheme association.

This separation is deliberate for the current scope. Do not introduce a scheme relationship, runtime compatibility check, routing component or schema migration without an approved product contract that defines how a profile is selected, what compatibility means, and how unsupported combinations fail. The catalogue remains migration-maintained and SELECT-only to the runtime database role.


## Day 12 scheme integration requirements and compatibility boundary (31 December 2026)

No scheme integration component is introduced. PaymentSchemeDB remains an isolated, read-only catalogue. The card model's network attribute is not a scheme-profile foreign key; transactions have no scheme reference; merchant records have no scheme association; and the payment service does not resolve catalogue profiles. This avoids coupling payment mutations to descriptive metadata before selection and compatibility semantics are approved.

A future design must define deterministic profile selection, card and merchant compatibility, geography, profile lifecycle, operation mapping, failure timing, transaction atomicity/idempotency, evidence snapshotting and replay semantics before introducing relationships or routing. See [Payment Scheme Integration Requirements](PAYMENT_SCHEME_INTEGRATION_REQUIREMENTS.md). No migration or runtime code change is part of Day 12.


## Days 13–17 transaction lifecycle hardening

The existing service continues to use a card-row lock for authorization and a transaction-row lock for capture, settlement and refund. This milestone adds PostgreSQL integration regressions for valid concurrent partial captures, capture-versus-settlement and settlement-versus-refund interleavings. The assertions focus on persisted totals, state and lifecycle-event consistency rather than assuming a particular thread wins. The tests use independent sessions and the existing bounded concurrency harness.

The milestone does not change transaction boundaries, locks, persistence models, API schemas or migrations. Existing idempotency coordination remains transaction-scoped advisory locking with the mutation and replay response committed in the request transaction. The added interleaving tests are not a proof of every possible schedule or infrastructure failure.

**Balance-model limitation:** authorization subtracts the authorized amount from `Card.balance`. Capture does not release any uncaptured authorization remainder, and refund does not restore `Card.balance`. The code does not currently model separate ledger, posted balance, available balance or authorization-hold records. This behavior is documented as an unresolved product/domain decision, not silently redefined as a complete financial ledger. Any future change requires a specified balance model, authorization expiry/reversal behavior, partial-capture release rules, refund-credit rules, transaction/audit semantics and migration/reconciliation plan.
