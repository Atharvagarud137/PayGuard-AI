# PayGuard-AI

**A Payment Integration Reliability Lab for reproducible synthetic payment failure testing.**

PayGuard-AI models a payment lifecycle with FastAPI, PostgreSQL, a React/TypeScript dashboard, and automated tests. It is a software-testing simulation, not a payment processor. It does not connect to Visa, Mastercard, an acquirer, a bank, or a production payment network.

> **Data boundary:** use synthetic test data only. Do not submit or store real PANs, CVVs/CVCs, cardholder data, payment credentials, or production transaction data.

## Current status (15 December 2026)

Days 1–24 have implementation and test coverage on `main`. The reliability lab includes PostgreSQL-backed payment lifecycle and idempotency, append-only audit history, declarative scenarios with persisted evidence/reports/replay metadata, authorization failure-stage simulation, webhook outbox/dispatch/retry/order/signature controls, and controlled PostgreSQL concurrency tests. Day 24 adds concurrent conflicting-refund coverage: two requests use the same idempotency key with different synthetic refund amounts; the test asserts one success, one HTTP 409, one persisted winning refund, and one lifecycle event, replay record and audit event. The repository-wide audit additions were verified by [CI run #164](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49458469378): **275 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), dashboard Oxlint (0 warnings/errors), and both dependency audits passed**. Python audit found no known vulnerabilities; npm audit found zero vulnerabilities. No exactly-once delivery or production payment capability is claimed.

| Area | Current state |
|---|---|
| Payment lifecycle | Card issuance, authorization, capture, settlement, full and partial refunds |
| Persistence | PostgreSQL through SQLAlchemy repositories and Alembic migrations |
| Transaction correctness | Row locks for card/transaction mutations; request-scoped DB transactions |
| Idempotency | Authorization, capture, settlement and refund |
| Audit | PostgreSQL hash chain, integrity verification, DB triggers blocking ordinary update/delete/truncate |
| Security baseline | Shared service/admin API keys, controlled CORS, safe errors, request-size limit, security headers, redaction |
| Dashboard | React 19 / TypeScript / Vite 8 |
| Scenario lab | Typed models, versioned PostgreSQL scenario/run snapshots, deterministic runner, assertions, persisted step/assertion evidence, timeline, versioned JSON report and replay metadata implemented. |
| Webhook reliability | Versioned immutable event envelopes, atomic payment/outbox persistence, destination-scoped dispatch worker, loopback-only receiver configuration, persisted delivery outcomes, capped exponential retry backoff, due-time eligibility and bounded attempts with dead-letter transition. Stale in-progress recovery and delivery replay remain future work. |
| Failure injection | Authorization-only `POST_COMMIT_RESPONSE_LOSS` surrogate and controlled post-commit interruption/recovery test are CI-verified. The interruption is a test-session seam, not an OS process kill or infrastructure crash. Earlier pre-mutation/pre-commit stages remain future work. |
| API/unit | Latest verified CI run #146: 264 passed (1 warning) |
| Browser E2E | Latest verified CI run #146: 6 passed (2 warnings); local E2E remains unrun |
| Dependency audits | Latest verified CI run #146: Python and JavaScript audits passed; no known Python vulnerabilities and zero npm vulnerabilities |
| AI RCA / test generation | Planned, not implemented |
| OpenTelemetry / metrics | Not implemented |
| Distributed rate limiting | Not implemented; deployment gateway/reverse proxy responsibility |
| PCI DSS | No assessment or compliance claim |

These results apply to the reviewed commit; they do not guarantee future runs. Local Python syntax compilation, Alembic head/history checks, the dashboard production build, and all 143 Python unit/API tests completed successfully. The prior `pytest-results.txt` run recorded 149 setup errors because no database URL was configured; those errors preceded test assertions and were resolved by using an isolated disposable PostgreSQL container. Local browser E2E was skipped because port 8000 is used by another project; its CI job passed. See [the roadmap baseline record](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md) for details.

## Scenario lab foundation

The scenario lab now supports typed scenario/step/assertion/run/result schemas, versioned PostgreSQL scenario definitions and frozen run snapshots, deterministic step execution through caller-injected handlers, assertion evaluation and run finalization, persisted step/assertion evidence and ordered event timelines, versioned JSON report artifacts/schema, and replay metadata/replay creation tied to the source run's frozen snapshot. Replay execution remains caller-injected and is tested for fixed handlers and clock; it does not claim general nondeterministic or real-payment reproducibility. See [the scenario domain model specification](docs/SCENARIO_DOMAIN_MODEL.md) and [the roadmap](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md).

## Day 11–16 failure-injection and retry scenarios

- **Day 11:** ADR-002 defines pre-mutation, pre-commit rollback and post-commit response-loss boundaries. CI [#109](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46347389404) passed all three jobs. This was a design-only increment.
- **Day 12:** authorization-only `POST_COMMIT_RESPONSE_LOSS` requires an idempotency key, commits authorization/lifecycle/audit/idempotency state, then returns synthetic HTTP 504. CI [#110](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46568819494) passed all three jobs.
- **Day 13:** persisted scenario tests same-key/same-payload recovery after response loss. CI [#111](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46803237899) passed all three jobs.
- **Day 14:** persisted scenario tests same-key/different-payload conflict. The retry returns HTTP 409 without a second mutation. CI [#112](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/47028825240) passed all three jobs.
- **Day 15:** ambiguous-outcome tests distinguish pre-processing timeout from post-commit response loss and reject unsupported mid-processing injection. CI [#114](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/47280125488) passed all three jobs.
- **Day 16:** controlled post-commit interruption followed by same-key recovery verifies one durable authorization, one balance debit, one idempotency record and one audit event. The test now cleans up its synthetic card, transaction, lifecycle events and idempotency record while preserving append-only audit history. CI [#116](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/47491672498) passed all three jobs: 207 Python unit/API tests, 6 dashboard E2E tests and dependency audits.

The legacy `TIMEOUT` value is raised before payment processing. It is not a mid-transaction timeout. The post-commit HTTP 504 is a deterministic ambiguity surrogate, not a TCP disconnect, process crash or infrastructure outage. No genuine mid-transaction injection is claimed until a deterministic transaction-stage seam is implemented. All scenario handlers are test-only; no default runtime scenario handlers are registered.


## Day 17 webhook event model (6 December 2026)

- Typed event envelope with UUID identity, event type, schema version, aggregate identity, occurrence time, correlation ID and JSON payload.
- Payload validation rejects non-JSON values, non-finite numbers, nested sensitive-field names and payloads larger than 32 KiB. This is a key-name guard, not a general DLP system; synthetic-only data remains mandatory.
- PostgreSQL migration `009_webhook_event_model` adds immutable webhook event records and delivery records unique by event/destination. Constraints enforce supported event types, object payloads, non-negative attempt counts and consistent delivery-state timestamps.
- Delivery states are `pending`, `in_progress`, `delivered`, `retryable` and `dead_letter`. Domain transitions are validated; attempts increment when a delivery enters `in_progress`.
- Runtime permissions allow event SELECT/INSERT only. Delivery updates are restricted to status, attempt/timestamp and error fields; DELETE is denied.
- Unit tests cover schema validation, sensitive-key rejection, payload size/JSON limits, timestamp rules and legal/illegal lifecycle transitions. PostgreSQL tests cover persistence, event/destination uniqueness and runtime privileges.
- Implementation: [`53e1050`](https://github.com/Atharvagarud137/PayGuard-AI/commit/53e1050bd4f2f4be69b1e20e4efddeeeda8b13bc).
- CI: [run #121](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/47607442531) passed all three jobs: 221 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), and dependency audits.
- Day 17 was limited to the event model and persistence. The outbox was added on Day 18 and the dispatch worker/local receiver on Day 19, as recorded below. Retry scheduling and delivery replay remain future work. No local test or migration execution was performed for these milestones; CI is the verification evidence.

## Day 18 atomic webhook outbox (7 December 2026)

Payment authorization (approved or declined), capture, settlement and refund now enqueue a versioned immutable event plus a pending delivery record in the same SQLAlchemy transaction as the payment mutation, audit entry and idempotency result. The outbox helper never commits independently. It flushes the event before its foreign-key-dependent delivery row. A rollback test injects failure after the outbox flush and verifies that payment changes and new outbox rows are rolled back together.

CI [run #125](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/47743596204) passed all three jobs: 223 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), and dependency audits. No local test execution is claimed. The destination is currently a fixed synthetic identifier (`local-receiver`). Day 19 adds destination-scoped dispatch and a loopback-only receiver; retry scheduling and delivery replay remain future work.


## Day 19 webhook worker and local receiver (9 December 2026)

- A one-shot worker claims pending delivery rows for one destination using PostgreSQL `FOR UPDATE SKIP LOCKED`, increments the attempt count through the domain lifecycle transition, and commits `in_progress` before making the HTTP request. It does not hold a database row lock during network I/O.
- The worker sends the versioned event envelope with event ID/type headers. HTTP 2xx is persisted as `delivered`; non-2xx responses and transport errors are persisted as `retryable` with a sanitized error and an immediately eligible `next_attempt_at`. The Day 19 worker does not select retryable rows; Day 20 adds backoff and bounded retry behavior.
- Dispatch is destination-scoped (default `local-receiver`) so a worker configured for one receiver cannot consume another destination's outbox rows. Batch size is bounded to 1–100 and request timeout to 30 seconds.
- Receiver URL validation permits only explicit HTTP loopback targets (`localhost`, `127.0.0.1`, `::1`), with no credentials, query string or fragment. The standalone synthetic FastAPI receiver validates the event schema and acknowledges the event; it logs identifiers only and does not persist or forward event payloads.
- Local demo: start the receiver with `uvicorn app.webhook_receiver:app --host 127.0.0.1 --port 9001`; set `PAYGUARD_WEBHOOK_RECEIVER_URL=http://127.0.0.1:9001/webhooks`; then run `python -m app.services.webhook_worker`. The worker processes up to 10 pending rows for `local-receiver` per invocation.
- Tests use a real local HTTP server and PostgreSQL to verify successful POST delivery, persisted `delivered` evidence, non-2xx response persistence as retryable, destination isolation, URL restrictions, batch validation and receiver schema/sensitive-field validation.
- Implementation commits: [`43c4f8d`](https://github.com/Atharvagarud137/PayGuard-AI/commit/43c4f8dc0f57ac7df3f40c9d87e38e02992a2241), [`8f534f8`](https://github.com/Atharvagarud137/PayGuard-AI/commit/8f534f8519a695734ccc8d3a72b2c78e42f032b1), and correction [`c5893dc`](https://github.com/Atharvagarud137/PayGuard-AI/commit/c5893dc52bbe7325b531cb5777fc05ff1cf3dba1).
- CI: [run #129](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/48222283212) passed all three jobs: **235 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), and dependency security audits**. Python syntax compilation, Alembic validation, migration application and runtime privilege setup also passed.
- Corrections: run #128 exposed that the initial worker selected pending rows for every destination and tests depended on an empty outbox. The worker now filters by destination and tests use isolated destination IDs. Failed first attempts remain retryable rather than terminally dead-lettered. Run #128 is a failed historical run, not a verification pass; run #129 is the successful gate.
- Limitations: no local tests or migrations were run. The receiver is synthetic and loopback-only. The receiver itself does not persist receipts. If the worker stops after the receiver accepts but before the delivery outcome commits, the row may remain `in_progress`; automatic lease recovery is not implemented. This is not an exactly-once delivery guarantee. Retry scheduling/backoff and stale in-progress recovery remain future work.


## Day 20 bounded webhook retry policy (12 December 2026)

The one-shot webhook worker now supports persisted, due-time retry scheduling with capped exponential backoff. Defaults are a 30-second initial delay, a 15-minute cap and five total HTTP attempts; configuration is validated before a delivery row is claimed. Retryable records are selected only when `next_attempt_at` is due. A successful 2xx response becomes `delivered`; a failed attempt at the configured limit becomes terminal `dead_letter`. Other failures remain `retryable` with sanitized error details and a persisted next-attempt timestamp.

- A timezone-aware injectable clock makes retry eligibility and attempt progression deterministic in tests.
- Tests cover exponential delay and cap, invalid policy configuration, no early retry, successful due retry, bounded attempt count and terminal dead-letter persistence.
- Implementation: [`0ae1ecd`](https://github.com/Atharvagarud137/PayGuard-AI/commit/0ae1ecd1a862f816ba770efc9d4af17657f6aee4).
- CI [#131](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/48978816951) passed all three jobs: **245 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), and dependency security audits**. The Python job passed syntax compilation, Alembic validation/migration application and runtime DB privilege setup. The audit reported no known Python vulnerabilities and zero npm vulnerabilities.
- Limitations: no local tests or migrations were run. There is no jitter, replay API, stale `in_progress` lease recovery or always-running scheduler. The worker remains a one-shot batch process and must be invoked periodically by an external scheduler.

## Day 22 webhook ordering and signature verification (13 December 2026)

- Webhook delivery selection is ordered by event `occurred_at`, then `event_id`, with delivery identity providing deterministic ordering for otherwise equivalent candidates.
- A later event for the same aggregate and destination is held while an earlier event has not reached `delivered`. A dead-lettered earlier event therefore blocks later events rather than silently violating order.
- The worker signs the canonical JSON event body with HMAC-SHA256 and sends the `X-PayGuard-Signature` header. Canonical serialization sorts object keys, uses compact separators and UTF-8, and rejects non-finite JSON numbers.
- The receiver verifies the signature against the raw request body before parsing/validating the event. Signature comparison uses a constant-time comparison. The signing secret is configured with `PAYGUARD_WEBHOOK_SIGNING_SECRET`; the synthetic fallback key is restricted to `PAYGUARD_ENV=test`.
- Tests cover canonical serialization, tampering and invalid signatures, signature transmission, `occurred_at` ordering, and blocking later events when an earlier delivery is unfinished/dead-lettered.
- Implementation commits: [`1a44411`](https://github.com/Atharvagarud137/PayGuard-AI/commit/1a44411df00ad666961dd57245d23b71f77e2d9a), [`3468fc1`](https://github.com/Atharvagarud137/PayGuard-AI/commit/3468fc17b491fd6481873e8e784fef4f8d0325a6), [`fb8e66b`](https://github.com/Atharvagarud137/PayGuard-AI/commit/fb8e66b00916e6fbdcd29f3b283a61a61c6e1638), [`c5ea719`](https://github.com/Atharvagarud137/PayGuard-AI/commit/c5ea719ed6261104225c27f94206daa8e739fc4e), [`8932df2`](https://github.com/Atharvagarud137/PayGuard-AI/commit/8932df2d8b94b12fa1169ca39428ad242646d14c), and final test correction [`059fba3`](https://github.com/Atharvagarud137/PayGuard-AI/commit/059fba3bf15bf2b5d93135442bd79a68849eec10).
- CI: [run #142](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49079927347) passed all three required jobs: **254 Python unit/API tests (1 warning), dashboard E2E tests, and dependency security audits**.
- Limitations: ordering is based on producer-supplied `occurred_at` timestamps, not independently established causal order. A dead-lettered earlier event blocks later events until operational intervention; an automated redrive/recovery workflow is not implemented. HMAC authenticates possession of the shared secret but does not provide payload encryption or replay prevention. No exactly-once delivery guarantee is claimed.

## Day 23 controlled concurrency harness (14 December 2026; complete)

The API concurrency tests now share a reusable barrier-controlled runner with configurable worker count and bounded synchronization timeouts. Worker functions receive stable indexes, begin only after all workers reach a common start gate, and return results in index order. An optional caller-thread callback coordinates staged race tests with Events. The authorization, capture and refund lifecycle races use this harness; idempotency duplicate-request tests use the same start gate and Event-based overlap coordination instead of polling PostgreSQL lock tables with fixed sleep intervals. Unit tests cover synchronized release, indexed result ordering, callback timing, invalid parameters and worker exception propagation. Existing PostgreSQL integration assertions continue to verify persisted payment invariants. Synthetic test records only; no payment-service runtime behavior was changed.

- Implementation commit: [`da17902`](https://github.com/Atharvagarud137/PayGuard-AI/commit/da179020d13c0bb2c99f098a6567405cdeaad83d).
- CI: [run #145](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49211869523) passed all three required jobs: **264 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), and dependency security audits**. Python audit reported no known vulnerabilities; npm audit reported zero vulnerabilities.
- Limitations: this is a test-only synchronization utility, not a runtime concurrency controller. Python worker threads cannot be forcibly terminated, so worker-local blocking operations must use their own bounded waits. No production payment behavior or database locking implementation was changed.

## Payment lifecycle

```text
Card issuance
    |
    v
Authorization -----> DECLINED (terminal business outcome)
    |
    v
Capture
    |
    v
Settlement
    |
    +----> Partial refund(s) ----> REFUNDED
    |
    +----------------------------> REFUNDED
```

The domain layer validates lifecycle transitions and monetary invariants. PostgreSQL constraints provide additional persistence-level checks.

## Architecture

```text
React / TypeScript dashboard
          |
          | HTTP
          v
FastAPI routes and request validation
          |
          v
PaymentService / domain state machine
          |
          +---- PostgreSQL card repository
          +---- PostgreSQL transaction repository
          +---- PostgreSQL audit repository
          +---- PostgreSQL idempotency repository
                         |
                         v
                    PostgreSQL
```

The API owns the SQLAlchemy session and transaction boundary. Repositories flush changes but do not commit. Payment state, lifecycle events, audit records and idempotency responses are committed together by the request handler.

### Concurrency and idempotency

- Authorization locks the card row with `SELECT ... FOR UPDATE` before checking/updating its balance.
- Capture, settlement and refund lock the transaction row before lifecycle read-modify-write operations.
- Idempotency uses a transaction-scoped PostgreSQL advisory lock for each key.
- The first request stores its request fingerprint and response in the same transaction as the payment mutation.
- The same key and same request replays the stored response. Reusing a key with a different request returns HTTP 409.
- Requests without an idempotency key remain non-idempotent.

The concurrency tests use independent PostgreSQL sessions. They establish the tested scenarios, not a universal exactly-once guarantee for every possible failure mode or deployment.

### Audit integrity

Audit inserts are serialized into a sequence/hash chain. PostgreSQL triggers reject ordinary updates, deletes and truncation. An admin-protected endpoint verifies the chain. This is tamper-evident against normal application/database operations, not immutable against a database owner or superuser able to disable triggers and rewrite data. There is no external signed anchor or WORM archive.

## Security boundary

- `PAYGUARD_ENV` defaults to `production`; local development must explicitly set `development`.
- Production requires `DATABASE_URL`, `PAYGUARD_API_KEY` and `PAYGUARD_ADMIN_API_KEY`. API keys must be at least 32 characters.
- Business/dashboard routes use `X-API-Key`; audit routes use `X-Admin-API-Key`.
- Test reset is disabled by default and can only be enabled in `test` mode with a separate token.
- Failure simulation and FastAPI docs are disabled outside development/test.
- CORS requires explicit origins in production. Wildcard origins are rejected.
- Request bodies are limited to 64 KiB by default (configurable from 1 KiB to 1 MiB).
- Validation errors do not echo submitted values; unexpected errors return a generic response.
- Logs and audit fields pass through redaction helpers.

These are code-level controls, not a complete identity platform. There is no per-user authentication/RBAC, API-key rotation workflow, built-in rate limiter, or production secret manager. HTTPS, gateway rate limiting, network controls, secret storage/rotation and monitoring must be supplied by a deployment environment.

**Dashboard production limitation:** the current dashboard client calls `http://localhost:8000/api/v1` and does not attach `X-API-Key`. It is a local development/test UI, not a production-ready authenticated frontend. Do not expose it as a production operations console without changing its API configuration and credential flow.

## Repository documentation

| Document | Covers |
|---|---|
| [Product requirements](docs/PRD.md) | Product scope, non-goals and requirements |
| [Architecture](docs/ARCHITECTURE.md) | Runtime boundaries, transactions, locks, idempotency, audit and webhook persistence |
| [Scenario domain model](docs/SCENARIO_DOMAIN_MODEL.md) | Typed contracts, storage boundary and Day 6 runner behavior/limitations. |
| [API specification](docs/API_SPEC.md) | Routes, headers, request behavior and responses |
| [Test strategy](docs/TEST_STRATEGY.md) | PostgreSQL integration, concurrency, security and E2E tests |
| [Technology stack](docs/TECH_STACK.md) | Runtime and development tools |
| [Setup guide](docs/SETUP.md) | Local PostgreSQL, backend, dashboard and test commands |
| [AI pipeline](docs/AI_PIPELINE.md) | Proposed, not implemented, AI workflows |
| [Playwright vs Selenium](docs/playwright-vs-selenium-payguard-ai.md) | Browser automation choice |
| [Historical GitHub audit](docs/reference/github-vs-local-audit.md) | Earlier repository snapshot, superseded by current status |
| [Recovered project context](docs/reference/payguard-ai-context-from-chatgpt.md) | Historical decisions and prior work |

## Run locally

See [docs/SETUP.md](docs/SETUP.md) for the full setup. In brief:

1. Start a local PostgreSQL instance and create a development database.
2. Set `PAYGUARD_ENV=development` and `DATABASE_URL`.
3. Run `alembic upgrade head`.
4. Start the API with `uvicorn app.main:app --reload --reload-dir app --port 8000`.
5. In `dashboard/`, run `npm ci` and `npm run dev`.

The dashboard currently targets `http://localhost:8000`.

## Test and CI commands

The CI workflow separates the suites:

```powershell
# Requires a dedicated PostgreSQL test database and migrations at head
pytest tests/unit tests/api -v --tb=short

# Requires the backend and Vite frontend to be running in test mode
pytest tests/e2e -v --tb=short

# Dashboard production build
cd dashboard
npm ci
npm run build

# Optional local lint command
npm run lint
```

CI run #39 used Python 3.12, PostgreSQL 16 and Node.js 22. It ran the Python unit/API suite, Playwright Chromium E2E suite, `pip-audit`, and `npm audit --audit-level=high`.

**Test-database warning:** fixtures require an already-migrated disposable PostgreSQL database and do not create or drop ORM tables. Point tests only at a dedicated disposable database, never a development or production database.

## Scenario evidence and timeline (implemented)

Scenario runs can be created from an immutable stored scenario version, and a terminal runner result can be submitted against that run ID. Step and assertion results, structured events and the run lifecycle are persisted in one database transaction. Timeline queries return a deterministic sequence; evidence records are ordered by the definition's step/assertion ordinals. The evidence tables are insert-only for the runtime role. Common field names associated with PAN/CVV/CVC, card numbers, raw request/response bodies, credentials, secrets, passwords and API keys are rejected in scalar evidence. This is a key-name guard, not a substitute for synthetic-only data discipline. The runner still uses caller-injected handlers and is not wired to live payment operations. CI run [#99](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45935233245) passed all three jobs: 187 Python/unit/API tests (1 warning), 6 E2E tests (2 warnings), and dependency audits. No local tests or local migration run were performed.

API endpoints added:
- POST /api/v1/scenarios/{scenario_id}/versions/{version}/runs
- POST /api/v1/scenario-runs/{run_id}/evidence
- GET /api/v1/scenario-runs/{run_id}/evidence
- GET /api/v1/scenario-runs/{run_id}/timeline

## JSON report artifact (Day 9 complete)

Terminal scenario evidence is rendered as a versioned JSON report with summary counts, deterministic failure classification, reproduction metadata, the frozen-snapshot digest, step/assertion results (including expected and observed values) and ordered timeline. The current report endpoint returns schema v2; schema v1 remains available for compatibility.

- GET /api/v1/scenario-runs/{run_id}/report
- GET /api/v1/scenario-run-reports/schema/1
- GET /api/v1/scenario-run-reports/schema/2

The report is generated from persisted evidence and does not execute payment operations. CI run [#101](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46103670172) passed all three jobs: 192 Python/unit/API tests (1 warning), 6 E2E tests (2 warnings) and dependency audits.

## Current limitations and roadmap

- Days 1–23: implementation milestones complete, including the controlled concurrency harness. Day 23 implementation passed [CI #145](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49211869523); its documentation closure passed [CI #146](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49212063005).
- Day 24: complete (15 Dec). PostgreSQL-backed concurrent duplicate-request coverage and a conflicting-refund race using the same key with different payloads. Exactly one conflicting request succeeds; the other returns HTTP 409. Only the winner's mutation, one lifecycle event, one replay record and one audit event persist. Verified by [CI #162](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49456297619) on commit `fb9d1fa`; all three required CI jobs passed.
- Day 25 (18 Dec target): lifecycle race implementation completed early on 16 Dec. Commit [0aa6cdb](https://github.com/Atharvagarud137/PayGuard-AI/commit/0aa6cdb43e0812ef2fb66f00f37b25af6291c4d7) passed [CI #166](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49710126223): 275 Python unit/API tests, 6 dashboard E2E tests and both dependency audits. All three required jobs passed. The CI reported one Python deprecation warning and two E2E warnings. No local test execution was performed.
- Day 26: complete early on 17 Dec. Evidence-backed scenario-run overview, deterministic failure classification, schema-v2 report reproduction metadata and dashboard empty/loading/error states. Verified by [CI #170](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49991722995): 278 Python unit/API tests (1 warning), 7 dashboard E2E tests (2 warnings), lint/build, migrations and both dependency audits passed.
- Day 27: implementation complete (21 Dec); formal closeout CI pending on latest documentation commit. Scenario library API/UI with search and immutable-version inspection; CLI list/show/run/replay/export; accessible workspace navigation and CLI smoke coverage. Implementation commit `c63ea92` passed [CI #174](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/50721680006): 283 Python unit/API tests (1 warning), 7 dashboard E2E tests (2 warnings), lint/build, migrations and both dependency audits passed.
- Day 28 (21 Dec): synthetic merchant/run workflow, progress and result inspection.
- Day 29 (22 Dec): dashboard usability/accessibility polish and Vercel staging deployment.
- Day 30 (23 Dec target): final deployment and readiness decision. Dates remain targets, not permission to compress acceptance criteria.
- AI assistance remains deferred until the deterministic reliability foundation is complete.

No PCI DSS compliance, production payment capability, regulatory certification, or unrestricted exactly-once processing is claimed.

## Day 25 lifecycle races (implemented; completed early on 16 December 2026)

The concurrent capture test now races distinct synthetic amounts (600.00 and 700.00) and verifies the persisted captured amount is one permitted outcome and never exceeds the authorized amount. The concurrent refund test races the same distinct synthetic amounts and verifies the persisted refund does not exceed the settled amount and the remaining refundable balance is non-negative. Existing lifecycle-state and event-history assertions remain in place.

- **Implementation commit:** [0aa6cdb](https://github.com/Atharvagarud137/PayGuard-AI/commit/0aa6cdb43e0812ef2fb66f00f37b25af6291c4d7).
- **CI:** [run #166](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49710126223) passed all required jobs: 275 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), Python dependency audit with no known vulnerabilities, and npm audit with zero vulnerabilities. CI also completed syntax validation, Alembic configuration checks, database migrations, dashboard lint and build.
- **Limitations:** only the tested competing capture/refund cases are established; this is not a universal concurrency or exactly-once guarantee. Tests ran in GitHub Actions, not locally. Day 24 is complete and verified by CI #162; Day 25 is independently complete and verified by CI #166.


## Day 26 evidence/report improvements and dashboard overview (17 December 2026; complete early)

Day 26 adds a PostgreSQL-backed scenario-run overview to the dashboard and improves the persisted-evidence report contract without introducing AI or inferred root-cause claims.

- **Implementation commit:** [`d25cf0d`](https://github.com/Atharvagarud137/PayGuard-AI/commit/d25cf0db8e15e04bdf11fe383b6c88a7a07276c0).
- **Report compatibility correction:** [`c2b25fa`](https://github.com/Atharvagarud137/PayGuard-AI/commit/c2b25fa4709e676aa886453c85396759a86985a1) keeps the existing schema-v1 report model and JSON Schema endpoint intact, and publishes the enriched current report as schema v2.
- **API:** `GET /api/v1/dashboard/scenario-runs` returns aggregate counts across persisted run statuses and the ten most recent verified run snapshots. Recent entries include scenario/version, run status and timestamps, replay source, snapshot digest, failure classification, failed step/assertion counts and report availability. Counts are derived from PostgreSQL; no synthetic dashboard metrics are fabricated.
- **Failure classification:** `step_execution_failure`, `assertion_failure`, `run_execution_failure`, `unclassified_failure` or `none`, based only on persisted step/assertion outcomes and run failure metadata. This is deterministic categorization, not AI root-cause analysis.
- **Report v2:** adds classification and reproduction metadata (scenario ID/version, run ID, replay source, timestamps and frozen snapshot digest). Existing assertion results continue to carry expected/observed values and messages. Schema v1 remains published at `/api/v1/scenario-run-reports/schema/1`; schema v2 is available at `/api/v1/scenario-run-reports/schema/2`.
- **Dashboard:** displays total and per-status run counts plus recent run activity, failure categories and report availability. Includes loading, empty, retryable error and refresh states; the overview is responsive and reads from the new API.
- **CI:** implementation run [#169](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49991492375) and report-versioning run [#170](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49991722995) passed all three required jobs. Final run #170 on commit `c2b25fa`: **278 Python unit/API tests (1 warning), 7 dashboard E2E tests (2 warnings), dashboard lint/build passed, Python and npm dependency audits passed, Python syntax validation and Alembic configuration/migrations passed**.
- **Limitations:** overview displays aggregate status counts and at most ten recent runs; it is not a full run-history browser. Failure categories describe observed evidence only and do not establish an underlying external cause. The report endpoint returns v2; schema v1 remains available for consumers validating the older contract. Tests and migrations ran in GitHub Actions only; no local execution was performed. Synthetic data only; no production payment processing or PCI claim.

## Product pivot: Payment Integration Reliability Lab

PayGuard-AI's product direction is now to test how integrations behave under reproducible failure conditions, rather than expand the simulated gateway as an end in itself. The simulator remains infrastructure inside the lab.

Implemented capabilities include controlled ambiguous outcomes, retry/idempotency tests, durable webhook simulation, bounded retry scheduling, ordering/signature verification, controlled concurrency tests, deterministic assertions, structured evidence, replay metadata, versioned reports with deterministic failure classification, a PostgreSQL-backed scenario-run dashboard overview, scenario library/version browsing and CLI workflows. Remaining roadmap work includes the synthetic sample integration, richer run/results UI, Docker Compose/staging deployment and final readiness review. AI analysis remains deferred until the deterministic reliability foundation is complete.

**This pivot is a roadmap, not a claim that these features already exist.** The current implementation remains the synthetic payment lifecycle and reliability foundation described above.

### LinkedIn build-in-public plan

Milestone evidence is tracked at Days 1, 7, 10, 16, 22, 26, 29 and 30. The user has decided to prepare and publish the LinkedIn series only after the full 30-day plan is complete. No new LinkedIn drafts, publishing or scheduling work will be done during the roadmap. The existing Day 1 draft is retained as historical, unpublished content and will not be expanded during the plan.

### Roadmap and daily updates

- [30-day daily implementation roadmap](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md): planned daily increments, gates, deliverables and acceptance criteria.
- [Product requirements](docs/PRD.md): updated product direction, scope and non-goals.
- [Architecture](docs/ARCHITECTURE.md): current architecture and planned scenario-lab evolution.
- [Test strategy](docs/TEST_STRATEGY.md): current evidence and target scenario-testing strategy.
- [API specification](docs/API_SPEC.md): current API contract only; proposed scenario APIs are not implemented contracts.
- [AI pipeline](docs/AI_PIPELINE.md): AI is deferred and evidence-grounded, not an immediate build priority.

**Daily execution rule:** each day's work is committed directly to main only after inspecting the latest commit and CI. A failing CI run blocks the next planned day's task. README status, evidence and known limitations are updated on significant milestones. No PRs or history rewriting.


## Day 1 baseline status (20 November 2026)

Day 1 is complete in the repository's recorded baseline. Commit `fb18505` records the local verification results: 143 Python unit/API tests passed in 5.04 seconds against a disposable PostgreSQL 16 database with migration/runtime roles separated; `compileall`, Alembic head/history and the dashboard production build also passed. GitHub Actions run [#76](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/44740263945) passed all three jobs for `fb18505`, and run [#77](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/44741250041) passed all three jobs for completion commit `bd4aa96`.

Local browser E2E was not run because another project occupied backend port 8000; the CI E2E job passed. Local dependency-audit commands were not run in the recorded baseline, but the CI security-audit job passed. This scheduled run confirmed the repository record and CI; it did not rerun local tests or security tools because it still lacks an executable checkout/terminal.

## Day 2 documentation status (21 November 2026)

The product-scope gate is complete as a documentation-only increment. README, PRD, architecture and test strategy consistently describe PayGuard-AI as a **planned Payment Integration Reliability Lab** built on the existing modular monolith. Scenario definitions, deterministic assertions, evidence/replay, controlled failure injection, webhooks and concurrency are planned; no new scenario-engine implementation is claimed. Synthetic-data-only boundaries remain explicit, and AI is deferred until the deterministic evidence foundation exists. The Day 1 post draft is retained as historical, unpublished content. Further LinkedIn drafting is deferred until the entire 30-day roadmap is complete.


## Day 4 scenario storage design (23 November 2026)

Day 4 is complete as a design-only increment. Commit `b3bc41ca` was verified by GitHub Actions run [#83](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45107175082), which passed all three jobs. The accepted storage decision is documented in [ADR-001: Scenario storage and run evidence](docs/ADR-001-scenario-storage.md). The design uses the existing PostgreSQL database, versioned immutable scenario definitions, run records with frozen definition snapshots, and phased step/assertion/event evidence tables. It preserves the Alembic migration-owner/runtime-role split and explicitly addresses transaction boundaries for ambiguous post-commit outcomes.

No persistence code, ORM tables or migration were added on Day 4. Day 5 subsequently implemented definition/run snapshot storage; see the Day 5 record. Day 4 local tests, migration execution and local security tooling were not run.


### Day 4 verification evidence

- **Design/evidence commit:** [`b3bc41ca`](https://github.com/Atharvagarud137/PayGuard-AI/commit/b3bc41caf47b48277bebf894db937e2ea8325590).
- **CI:** run [#83](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45107175082) passed Python unit/API, dashboard E2E and dependency-security jobs.
- **Superseded run:** #82 was cancelled when the follow-up status correction commit was pushed; run #83 verified the current Day 4 commit.
- **Limitations:** documentation-only work. No local test execution, migration execution or local security-tool run was possible in this environment. No scenario persistence code or migration was added.


## Day 5 scenario persistence (24 November 2026)

The Day 5 persistence increment is implemented on `main`. CI runs [#87](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45321422221) and [#88](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45321699636) exposed Decimal and tagged-snapshot serialization defects; the final correction was verified by run [#89](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45321910212), which passed all three jobs. The increment includes insert-only, versioned scenario-definition storage, canonical SHA-256 payload digests, run creation from an exact persisted version, and frozen JSONB snapshots. Run status fields are queryable, and runtime permissions allow lifecycle-column updates without granting changes to definition versions or run snapshots.

The implementation adds PostgreSQL tables and an Alembic migration, a repository for definition/version and run-snapshot CRUD, integration tests, and restricted runtime privileges. No runner, step/assertion evidence tables, failure injection, report export or API endpoints were added in this increment. Local execution is unavailable in this scheduled environment; CI is the verification gate.
\n\n## Day 6 runner skeleton (25 November 2026)\n\nThe runner is implemented in `app/services/scenario_runner.py` with caller-injected handlers. It executes steps in declared order, passes previous outputs to handlers, rejects invalid/nested outputs through schema validation, sanitizes handler failures, skips dependent steps after failures and continues independent steps. Six runner tests are included in CI run [#91](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45359793956), which passed all three jobs.\n\nThe returned result is in-memory only. Assertions and finalization are Day 7 scope; run status deliberately remains `RUNNING` and assertion results remain empty. Step-level execution evidence is not persisted to PostgreSQL yet. No local execution was performed in this scheduled environment.\n\n## Deployment plan\n\nThe roadmap targets Vercel dashboard staging on Day 29 and final deployment/readiness validation on Day 30. Vercel hosts the dashboard; the Python API requires separately configured and verified backend hosting. Deployment depends on secure configuration, API reachability, CORS and synthetic-only validation.

## Replay metadata and deterministic replay (Day 10; CI verified run #105)

A replay request creates a new pending run tied to a source run's exact frozen snapshot and SHA-256 digest. The source must have terminal persisted evidence. Replay lineage is carried in `replay_of_run_id` and is visible in run records/reports.

- `POST /api/v1/scenario-runs/{run_id}/replays` creates replay metadata; it does not execute handlers.
- The caller-injected `replay_scenario` helper executes a pending replay record using the supplied handlers.
- Reproducibility tests compare normalized observable results under fixed handlers and clock. They exclude run IDs and timestamps and do not claim seeded or real-payment reproducibility.

CI run #105 passed all three jobs: 196 Python/unit/API tests (1 warning), 6 browser E2E tests (2 warnings), and dependency audits. No local tests were run.


## Day 21 webhook fault scenarios (13 December 2026)

Day 21 adds deterministic fault coverage for webhook delivery behavior. The worker tests now exercise a receiver that accepts an event but returns a failed acknowledgement, causing a retry to deliver the same event ID and payload again; a controllable acknowledgement gate that delays the receiver response; and persistent receiver failures that reach the configured dead-letter limit without extra attempts.

The duplicate-acceptance test makes the delivery semantics explicit: retrying after an ambiguous acknowledgement can produce duplicate delivery. This is at-least-once behavior, not exactly-once delivery. Consumers need idempotent handling keyed by the stable event ID. The delayed-ack test uses synchronization events rather than arbitrary sleep-based timing.

CI run [#134](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/48979348614) passed all required jobs: 248 Python unit/API tests (1 warning), 6 dashboard E2E tests (2 warnings), and dependency audits with no known Python vulnerabilities and zero npm vulnerabilities. No local test execution was performed; GitHub Actions is the verification evidence.


## Day 27 scenario library and CLI (21 December 2026; implementation complete, closeout CI pending)

Day 27 adds a scenario-management surface and command-line workflows to the deterministic reliability lab.

- **Scenario API:** `GET /api/v1/scenarios` lists scenario identities and available immutable versions; `GET /api/v1/scenarios/{scenario_id}/versions` lists stored versions.
- **Dashboard:** the Scenarios page supports searching scenario IDs, names, descriptions and tags, selecting an immutable version, and inspecting its stored definition. Workspace navigation exposes an accessible label and current-page semantics.
- **CLI:** `python -m app.cli list`, `show`, `run`, `replay` and `export` support scenario discovery, inspection, caller-injected execution/replay and JSON report export. Execution does not silently create payment handlers; callers must explicitly provide a handler factory.
- **Commits:** implementation [`5b6cd1d`](https://github.com/Atharvagarud137/PayGuard-AI/commit/5b6cd1da4267f30ab4d8eadc13c4b241081cf8ae); CLI smoke/accessibility follow-up [`c63ea92`](https://github.com/Atharvagarud137/PayGuard-AI/commit/c63ea924b80f33bb35a46c2e7525f4ea6432557e).
- **Implementation CI:** [run #174](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/50721680006) passed all three required jobs: 283 Python unit/API tests (1 warning), 7 dashboard E2E tests (2 warnings), dashboard lint/build, migrations and Python/npm dependency audits. The latest documentation commit does not yet have an associated CI run, so formal milestone closure remains pending.
- **Limitations:** the current E2E suite does not yet exercise the new Scenario Library page directly; API tests and CLI smoke coverage verify the new backend/CLI paths. Run/replay depend on explicit caller-provided handlers. Tests and migrations ran in GitHub Actions only; no local commands were run. Synthetic data only.
