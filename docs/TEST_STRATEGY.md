# PayGuard-AI test strategy

## Current verification baseline (30 December 2026)

The latest detailed implementation run is [GitHub Actions #397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574), on Day 7 card-issuance validation commit [`4af2f56`](https://github.com/Atharvagarud137/PayGuard-AI/commit/4af2f5691895c93b9d9ba9cd8e62893d0ec2ebcd). It passed:
- Python unit/API suite: 363 tests.
- PostgreSQL integration suite: 20 tests.
- Playwright Chromium E2E suite: 16 tests.
- Dashboard lint and production build.
- Python and JavaScript dependency audits.

This is 399 passing tests across the three test suites. Both Vercel deployment status checks succeeded for the implementation commit. A read-only hosted smoke test confirmed the dashboard and issue form rendered with the expected validation attributes; it did not create or modify hosted records.

The Day 6 card E2E regression verifies that one synthetic card can show activity from multiple merchants through separate transactions. Tests use isolated synthetic PostgreSQL data; they do not validate a real payment network or all possible concurrency schedules.


**Status date: 15 December 2026.**

## Testing objective

Validate payment lifecycle correctness, persistence, transaction atomicity, concurrency behavior, idempotency, audit integrity, security boundaries and the browser dashboard. The test count is not the goal; the goal is evidence for specific invariants and failure paths.

## Current test layers

| Layer | Location | Focus |
|---|---|---|
| Unit | `tests/unit` | Money handling, state machine, payment service, configuration and redaction |
| API / PostgreSQL integration | `tests/api` | Card/payment endpoints, dashboard, persistence, idempotency, audit, security and database concurrency |
| Browser E2E | `tests/e2e` | Dashboard rendering, cards, transactions and lifecycle inspection |
| Dependency audit | GitHub Actions | Python and JavaScript dependency vulnerability checks |

## Latest verified implementation CI evidence

GitHub Actions [run #164](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49458469378) completed successfully on the repository-wide audit implementation commit across all three jobs.

| CI check | Result |
|---|---|
| Python unit and API | 275 passed, 1 warning |
| Dashboard Playwright E2E | 6 passed, 2 warnings |
| Dashboard Oxlint | 0 warnings, 0 errors |
| Python dependency audit | Passed; no known vulnerabilities |
| JavaScript dependency audit | Passed; zero npm vulnerabilities |

The Python suite includes action-specific scenario contract tests and PostgreSQL rollback tests for authorization PRE_MUTATION and PRE_COMMIT stages. The E2E job also builds the dashboard and applies migrations/least-privilege grants. Remaining warnings are non-blocking Starlette/httpx and pytest fixture deprecations plus transitive Node dependency deprecations. The GitHub Actions Node 20 runtime warning was removed by upgrading to Node 24-compatible actions.

## Runtime privilege-boundary tests

The API test suite checks that the application role is not a table owner, cannot create schema objects, can perform the required card data operations and audit reads/inserts, and lacks audit UPDATE, DELETE, TRUNCATE and trigger-management privileges. Audit-maintenance and trigger tampering checks use the migration-owner connection rather than runtime credentials.

## PostgreSQL test requirements

The application and test fixtures require PostgreSQL. CI uses PostgreSQL 16.

- Set `DATABASE_URL` to the database used by Alembic and the application.
- Set `TEST_DATABASE_URL` to a dedicated disposable PostgreSQL database for pytest (or let it fall back to `DATABASE_URL`).
- Run `alembic upgrade head` before tests that exercise migration-installed triggers.
- Never use a development or production database for tests.

The test fixtures verify that Alembic migrations have already been applied; they do not create or drop tables. The runtime/test role has DML access only, while migrations and audit-maintenance tests use the migration-owner role. CI Python and E2E jobs use separate PostgreSQL services and role setups.

## Payment correctness and atomicity

The API tests verify:

- Authorization locks the card row before reading and changing its balance.
- Capture, settlement and refund lock the transaction row before lifecycle mutation.
- Payment state, transaction events, audit events and idempotency records share the request transaction on successful mutation paths.
- Injected failures after flush roll back the relevant financial state and associated writes.
- Database constraints reject selected invalid monetary states.

The concurrency tests use independent PostgreSQL sessions. They cover concurrent authorizations against one card balance, duplicate capture and competing refunds. Passing these tests supports those tested cases; it does not prove all possible concurrency schedules or failure modes.

## Idempotency coverage

Idempotency is tested for authorization, capture, settlement and refund.

- Same key + same request replays the stored response.
- Same key + different request returns HTTP 409.
- Concurrent duplicate requests serialize through a transaction-scoped PostgreSQL advisory lock.
- The mutation and replay record commit in the same transaction.
- A unique database constraint remains a second safeguard.
- Requests without a key remain non-idempotent.

The tests verify one committed mutation, one replay record and the expected audit effect for the concurrent duplicate scenarios. They do not establish a universal exactly-once guarantee across every network or infrastructure failure.

## Audit and security coverage

Audit tests cover event creation, query by transaction/correlation ID, redaction, hash-chain verification, detection of out-of-band modification, and rejection of ordinary UPDATE/DELETE/TRUNCATE statements.

Security tests cover service/admin key boundaries, the test reset token, production failure-simulation restrictions, PAN/CVV field rejection without echoing values, CORS origin handling, generic unexpected-error responses, response headers, no-store behavior, request-size limits and log redaction.

The audit hash chain is tamper-evident against ordinary application operations, not immutable against a database owner/superuser.

## Playwright E2E coverage

The E2E fixtures seed synthetic backend state through the API and use Playwright Chromium for the browser assertions. The frontend and backend are started separately from pytest. The E2E suite does not replace unit or API tests.

Current E2E cases cover card creation, required-field validation for a whitespace-only cardholder name, the absence of PAN/CVV/CVC form inputs, dashboard load, transactions page load/empty state, authorized transaction visibility and lifecycle inspection.

## CI workflow

The workflow has three jobs:

1. **Python Unit and API Tests:** Python 3.12, PostgreSQL 16, syntax check, Alembic validation/migration, then `pytest tests/unit tests/api -v --tb=short`.
2. **Dashboard End-to-End Tests:** PostgreSQL 16, Python 3.12, Node 22, `npm ci`, dashboard build, Chromium install, migrations, backend/frontend startup and `pytest tests/e2e -v --tb=short`.
3. **Dependency Security Audit:** `pip-audit -r requirements.txt` and `npm audit --audit-level=high`.

## Local commands

```powershell
# Use a dedicated PostgreSQL test database and apply migrations first
pytest tests/unit tests/api -v --tb=short

# With the test backend and Vite frontend already running
pytest tests/e2e -v --tb=short

# Dashboard build
cd dashboard
npm ci
npm run build
```

See [SETUP.md](SETUP.md) for database environment variables and the E2E reset-token configuration.

## Known test limitations

- The root pytest fixtures drop ORM tables after a session, so a disposable database must be recreated before repeating migration-dependent test runs.
- E2E tests require a separately running backend and frontend.
- The health endpoint is a liveness response, not a dependency readiness probe.
- No performance/load, chaos, multi-region, penetration or formal PCI DSS assessment is part of the current CI suite.
- No AI RCA or AI-generated test validation is implemented.

No PCI DSS compliance or production payment capability is claimed.


## Day 3 scenario schema validation

`tests/unit/test_scenario_models.py` adds 20 schema tests for scenario/step/assertion/run/result types, ordered dependencies, reference integrity, status lifecycle timestamps, scalar-only inert parameters, assertion expected/observed values and successful-run completeness.

**Local isolated evidence:** 20 passed in a temporary workspace using Pydantic 2.13.5, pytest 9.0.3 and a minimal `TransactionStatus` stub. This was not a full-repository test run. GitHub Actions run [#80](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/44981213809) then validated the repository commit: 163 Python/unit/API tests passed (1 warning), 6 browser E2E tests passed (2 warnings), and dependency audits passed. The runner, persistence, action-specific parameter contracts and report generation are not implemented.

## Target reliability-scenario testing strategy (planned)

The test strategy will evolve from endpoint/regression coverage toward evidence that scenario-defined invariants hold under controlled conditions. These capabilities are planned, not yet implemented.

### Scenario test layers
- **Schema/unit:** definition validation, step types, assertion types, canonical serialization and scenario-version rules.
- **Runner integration:** lifecycle, step sequencing, deterministic outcomes, failure handling and evidence persistence.
- **Replay:** re-execution with recorded seed/parameters and comparison of expected observable behavior.
- **Ambiguous outcomes:** request failure before processing, during processing and after commit, with stage semantics explicitly tested.
- **Idempotency/retry:** same key/same payload, same key/conflicting payload, retry after response loss and concurrent duplicates.
- **Webhook:** duplicate, delayed, out-of-order, failed, retry-exhausted and replay delivery.
- **Concurrency:** barrier-controlled races with invariant assertions, not arbitrary sleep-based timing.
- **Recovery:** worker restart, pending-job recovery and durable-state checks where implemented.
- **Evidence/reporting:** assertions, event timelines, sanitized records, reproducibility metadata and report schema.

### Invariant-focused examples
- One logical operation for a replayed idempotent request.
- Refund/capture totals never exceed modeled limits in tested schedules.
- Duplicate webhook delivery does not cause duplicate handling in the sample receiver.
- Out-of-order events are either safely handled or the scenario reports the defined failure.
- A committed operation whose response is lost is discoverable/replayable through the intended contract.

### Evidence requirements
Every scenario report should identify scenario/version, execution ID, inputs/parameters, expected assertions, observed results, timestamps, step outcomes and sanitized evidence. AI-generated explanations, if later used, are evaluated separately from deterministic test verdicts.

### CI policy
Each daily increment adds relevant regression coverage and runs existing CI. Failures block the next roadmap task. Never infer results from a commit or claim tests pass without run evidence.


## Day 4 storage design and planned persistence tests

[ADR-001: Scenario definition and run evidence storage](ADR-001-scenario-storage.md) is the accepted design for the upcoming persistence increment. The initial Day 5 tests must cover versioned definition insert/read, canonical digest and snapshot consistency, run creation tied to an exact definition version, uniqueness and positive-version constraints, timestamp/status checks, restrictive references, and runtime/migrator role separation. Subsequent runner/assertion/evidence increments add lifecycle-transition, step/assertion result and append-only event tests. The ADR is a design record, not evidence that persistence tests or migrations have run.


## Day 5 persistence tests (24 November 2026)

The persistence increment adds PostgreSQL integration coverage for definition round trips, ordered versions, insert-only version uniqueness, missing-definition handling, run creation, exact-version frozen snapshots, run retrieval/list filtering and pagination, invalid inputs, and runtime column privileges. Canonical digest comparison, tagged Decimal round trips that preserve numeric strings, and the 64 KiB payload limit are covered. CI run #86 passed all three jobs for the corrected import commit. Run #87 failed 6 persistence tests because plain JSON strings lost Decimal type identity; run #88 failed 3 run-snapshot tests because the create-run path still used the ordinary JSON serializer. The tagged serializer and corrected run-snapshot path are pending CI. Local PostgreSQL execution was unavailable in the scheduled environment.
\n\n## Day 6 runner skeleton tests\n\nRunner tests cover declared-order execution/context, missing handlers, dependency skips, independent-step continuation, sanitized failures, scalar-output validation, Decimal preservation and the deliberate RUNNING status pending Day 7 assertion evaluation. CI is the verification gate; local execution was unavailable.\n

## Day 7 of the 40-day card-management track: synthetic card creation and validation

The API rejects noncanonical date strings (including compact ISO dates, ISO week dates, unpadded dates and whitespace-padded dates), impossible calendar dates and past dates. It trims cardholder names, rejects blank or over-255-character values, validates configured networks and rejects balances that are zero, negative or have more than two decimal places. Extra `pan` and `cvv` fields are rejected and their submitted values are not echoed in validation responses. The dashboard adds required controls, a local-date minimum for expiry and two-decimal balance validation. The new Playwright regression confirms a whitespace-only cardholder name is rejected before submission.

CI run [#397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574) passed all three jobs: 363 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests; dashboard lint/build and both dependency audits passed. The hosted read-only smoke test passed for dashboard load and form attributes. A hosted write/create operation was deliberately not performed.

## Day 7 assertions and finalization

CI run [#93](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45749516234) passed all three jobs for the Day 7 implementation. The runner evaluates six assertion kinds against scalar step-output observations, fails missing/type-invalid observations, and finalizes run status based on both step and assertion results. Three added tests cover all-kind success, mismatch failure and missing-observation failure. Exact CI test counts were not available through the inspected API metadata, and no local suite was run.

Observations are supplied by injected handlers, not independent live payment, PostgreSQL or audit queries. Step and assertion evidence is not persisted yet.


## Scenario-run evidence and timeline

Day 8 adds CI coverage for run creation from a frozen version, result submission, reconstruction, timeline sequence ordering, evidence retrieval, duplicate-terminal submission rejection, snapshot mismatch rejection and append-only runtime table privileges. The runner emits ordered events for run start, step start/completion/failure/skip, assertion evaluation and run completion. Evidence scalar validation rejects common PAN/CVV/CVC, card-number, raw-payload and credential/secret key names, while preserving bounded scalar output values. CI run [#99](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45935233245) passed: 187 Python/unit/API tests (1 warning), 6 E2E tests (2 warnings) and dependency audits. Local execution remains unavailable in the scheduled environment.


## Day 9 JSON report tests (28 November 2026; verified)

The report service builds a versioned schema-v1 artifact from persisted run metadata and terminal evidence without re-execution. Unit tests cover passing and failed summary counts and ensure handler exception details are not exposed. API tests cover report retrieval, missing/pending runs, schema version 1 and rejection of unsupported schema versions. CI run [#101](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46103670172) passed all three jobs: 192 Python/unit/API tests (1 warning), 6 E2E tests (2 warnings), and dependency audits. No local execution was performed in the scheduled environment.

## Day 10 replay metadata and deterministic replay (29 November 2026; CI verified run #105)

- A replay request creates a pending run from a previously terminal run with persisted evidence. The new run references its source through `replay_of_run_id` and retains the exact frozen scenario snapshot and digest.
- `POST /api/v1/scenario-runs/{run_id}/replays` creates replay metadata; it does not execute handlers.
- The caller-injected `replay_scenario` helper executes a pending replay record using handlers supplied by the caller. The runner preserves replay lineage and the replay record's creation timestamp.
- Reproducibility tests compare the scenario digest, status, step outputs/errors, assertion observations and ordered event payloads using fixed deterministic handlers and a fixed clock. Run IDs and timestamps are excluded from the observable-result comparison.
- No seed is persisted because the current handler boundary has no seeded-randomness contract. This test does not claim reproducibility for nondeterministic handlers or real payment operations.
- CI run #105 passed all three jobs: 196 Python/unit/API tests (1 warning), 6 browser E2E tests (2 warnings), and dependency audits. No local tests were performed.


## Day 12 post-commit response-loss implementation

Day 11 ADR-002 defines the planned authorization failure stages. Day 12 implements only the allowlisted `POST_COMMIT_RESPONSE_LOSS` stage. API tests cover the synthetic 504 after commit, durable transaction/audit/lifecycle/idempotency evidence, same-key retry without a fault header, one transaction and one audit record, missing key rejection, unsupported operation, unknown values and production-disabled simulation. The `PRE_MUTATION` and `PRE_COMMIT` stages remain unimplemented and are deferred to later ambiguous-outcome work. Tests use isolated PostgreSQL and synthetic identifiers/data. The 504 surrogate does not prove behavior for a real TCP disconnect, process crash or infrastructure commit uncertainty.


## Day 13 authorization retry scenario (2 December 2026; CI pending)

A new API integration test composes the actual synthetic authorization endpoint with the declarative scenario runner and persisted evidence API. The first handler requests `POST_COMMIT_RESPONSE_LOSS` and records the 504 plus the committed response identity. The retry handler sends the same request with the same idempotency key and no failure header; it compares the replayed transaction ID, status and authorized amount with the stored response. A verification handler queries the isolated PostgreSQL test session.

The scenario asserts a replayed response, exactly one transaction, an `AUTHORIZED` transaction and a card balance reduced once. Additional test assertions check one authorization audit event, one idempotency record, persisted terminal evidence and ordered timeline steps. All API handlers are test-only injected functions. No local execution was possible in the scheduled environment; CI is the verification gate.


## Day 15 ambiguous outcome test coverage

The API integration suite distinguishes the deterministic boundaries currently supported:

- **Before processing:** legacy `TIMEOUT` is raised before the payment service mutates state. Tests verify unchanged balance and no transaction/idempotency record.
- **After commit:** `POST_COMMIT_RESPONSE_LOSS` commits authorization, audit and idempotency state before returning synthetic HTTP 504. A same-key retry returns the stored response and does not mutate state again.
- **During processing:** no deterministic transaction-stage seam exists. The suite verifies an unsupported mid-processing timeout value is rejected before mutation. This is an explicit limitation, not a simulated mid-transaction failure.

A synthetic HTTP 504 is not evidence of a TCP disconnect, worker crash or infrastructure outage. Tests use synthetic data and isolated PostgreSQL fixtures only.


## Day 17 webhook event and delivery model tests

The webhook unit suite validates the typed/versioned event envelope, JSON-object payload rules, the 32 KiB payload limit, timezone-aware timestamps, nested sensitive-key rejection, and rejection of non-JSON/non-finite payload values. Delivery tests exercise pending → in-progress → retryable → in-progress → delivered, terminal dead-lettering, attempt counting and rejection of invalid transitions or inconsistent lifecycle timestamps.

PostgreSQL integration tests verify event/delivery persistence, one delivery per event/destination, and least-privilege runtime access: event rows are read/insert only; delivery state columns are selectively updatable; deletes and broad table updates are denied. Migration `009_webhook_event_model` is applied in CI before tests. CI run [#121](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/47607442531) passed all three jobs: 221 Python unit/API tests (1 warning), 6 browser E2E tests (2 warnings) and dependency audits. No local tests or migration execution were performed.

The tests do not cover HTTP dispatch, receiver behavior, retry scheduling/backoff, signing, duplicate delivery handling or outbox atomicity; those are later roadmap increments.


## Day 23 controlled concurrency harness

The API race tests share a test-only runner that starts indexed workers behind one barrier. Worker count and synchronization timeout are explicit parameters; results are returned in worker-index order. An optional caller-thread callback supports staged race setup using Events. Authorization, capture and refund lifecycle race tests use the shared barrier. Concurrent duplicate idempotency tests pause the first payment operation and coordinate the second key-claim attempt with Events; they no longer poll PostgreSQL lock tables with a fixed sleep interval. The helper is not application runtime code and does not change payment locking or transaction behavior.

Unit coverage validates multi-worker release, stable result ordering, callback timing, invalid worker counts/timeouts and worker exception propagation. PostgreSQL integration tests continue to assert persisted balance, transaction, lifecycle-event, audit and idempotency invariants. All synchronization waits are bounded; a test worker must still use bounded waits for any worker-local operation because Python threads cannot be forcibly terminated safely.


## Day 23 CI evidence

The Day 23 implementation CI [run #145](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49211869523) and the documentation closure CI [run #146](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49212063005) both passed all three jobs. Each recorded 264 Python unit/API tests passed (1 warning), 6 dashboard E2E tests passed (2 warnings), and successful Python/JavaScript dependency audits. The shared `tests/concurrency.py` harness uses a barrier to release indexed workers together, bounded waits and an optional caller-thread callback. API tests use it for authorization/capture/refund lifecycle races and Event-coordinated duplicate-idempotency races. The harness is test-only; it does not change production locking or transaction semantics. It replaces fixed-interval PostgreSQL lock polling in the duplicate-request tests.


## Current-head verification addendum (27 December 2026)

The Day 1–8 scenario schema, persistence, runner, assertion and evidence test layers were reviewed against current `main` HEAD `2eb24393e2023b975edbc4b68e494361f72295e2`. GitHub Actions [run #292](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/51962263791) passed all three required jobs: Python unit/API/integration tests, dashboard lint/build and E2E, and Python/JavaScript dependency audits. The inspected workflow metadata exposes job success but not reliable aggregate test counts, so none are inferred here. Local execution is not claimed.

## Day 8 card lifecycle regression additions

`tests/api/test_card_lifecycle.py` now covers expiry projection on `GET /api/v1/cards` and `GET /api/v1/cards/{card_id}`. An expired card must be reported as `EXPIRED` in both read paths, including when the stored status is INACTIVE. The detail-read regression also refreshes the database row and confirms that the derived status is not persisted as a side effect of GET. Existing lifecycle tests cover ACTIVE/INACTIVE transitions, rejection of manual EXPIRED, and rejection of reactivation after expiry. These additions require CI verification on the exact commit before being marked passed.

The Day 8 Playwright regression in `tests/e2e/test_cards.py` now verifies the dashboard's complete ACTIVE → INACTIVE → ACTIVE interaction, including visible status and action-label changes. Existing security coverage protects card list/detail/status endpoints with the service API key and rejects real-card-data request fields. Day 8 exact-commit CI run #413 passed all three required jobs; the Day 9 tests are included in the 367 passing Python unit/API tests in exact-commit CI #443 for `5033e338ebba7ae12ac3891773987ff2b4957611`; both Vercel checks passed.



## Day 9 card expiry boundary tests

The card lifecycle API suite now adds explicit regression checks for:
- Read-only list projection: an expired card stored as INACTIVE is returned as EXPIRED, while a refreshed database entity remains INACTIVE.
- Expiry-date boundary: a card expiring on the current server-local date remains ACTIVE in both list and detail responses.

These complement existing tests for list/detail expiry consistency, manual EXPIRED rejection, expired-card reactivation rejection, ACTIVE/INACTIVE transitions, masking and protected card routes. The new tests were committed in `0ed4fd898b07dd9d871d114c42cbf32fa4ad3a60`; exact-HEAD CI is the acceptance gate and is pending.



## Hosted dashboard acceptance results (31 December 2026)

The user reports passing all six hosted dashboard acceptance checks below. Record these as user-confirmed manual acceptance results; no independent browser trace, screenshots, console export or test report was supplied in this conversation.

| ID | Hosted acceptance test | Result | Qualification |
|---|---|---|---|
| HOST-01 | Create and edit a synthetic merchant; verify persistence | Passed (user-confirmed) | No independent evidence artifact supplied. |
| HOST-02 | Execute hosted transaction workflows using controlled synthetic records | Passed (user-confirmed) | No independent evidence artifact supplied. |
| HOST-03 | Check responsive layout at mobile and tablet widths | Passed (user-confirmed) | Exact viewport dimensions and browser versions not recorded. |
| HOST-04 | Check keyboard navigation and accessibility | Passed (user-confirmed) | This is not a formal WCAG conformance audit. |
| HOST-05 | Inspect browser console and network errors | Passed (user-confirmed) | Console/network exports not supplied. |
| HOST-06 | Exercise hosted API failure and recovery behaviour | Passed (user-confirmed) | Failure method and recovery trace not supplied. |

**Acceptance status: 6/6 user-reported checks passed.** Keep these results separate from automated CI evidence. They support the hosted synthetic-data demo acceptance claim but do not establish production readiness, formal accessibility conformance, or exhaustive browser/device coverage.

Automated CI run [#426](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52904751494), for commit `6b75a3b9721fc26828175b738965df4d445323b7`, completed successfully: 367 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests passed. Dashboard lint/build and Python/npm dependency audits passed. Both Vercel status checks succeeded for the same commit.


## Payment scheme catalogue regression additions (31 December 2026)

The scheme catalogue API tests validate seeded Visa/Mastercard/RuPay debit and credit profiles, status/card-type/network filters, detail and not-found behavior, invalid filter values, configuration schema constraints, market/funding consistency, database integrity constraints and duplicate profile rejection. Service-key tests protect list and detail endpoints outside test mode. PostgreSQL privilege coverage asserts the runtime role can SELECT from `payment_schemes` but cannot INSERT, UPDATE or DELETE and is not the table owner. Playwright verifies all six dashboard profiles, card-type/network filters and read-only detail rendering. Exact-commit CI [#443](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52909676344) passed for `5033e338ebba7ae12ac3891773987ff2b4957611`: 367 Python unit/API tests, 20 PostgreSQL integration tests and 17 Playwright E2E tests passed; lint/build, Python/npm dependency audits and both Vercel checks also passed. The integrity tests use the migration-owner session only for deliberate invalid-row inserts; ordinary API tests continue to use the restricted runtime role. Hosted scheme listing/filter/detail was exercised read-only on 31 December 2026. Six profiles, each card-type/network filter, the combined CREDIT + RUPAY filter and RuPay Credit detail/close behavior were confirmed. The browser automation reported a result-counter mismatch that is not reproducible in the source-derived `visible.length` counter or the current Playwright assertions; retain it as an unconfirmed observation pending direct browser instrumentation. DevTools-level console/network and mobile/tablet viewport checks remain unavailable.


## Day 10 exact-commit CI evidence (31 December 2026)

GitHub Actions [run #443](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52909676344) passed on exact commit [`5033e338ebba7ae12ac3891773987ff2b4957611`](https://github.com/Atharvagarud137/PayGuard-AI/commit/5033e338ebba7ae12ac3891773987ff2b4957611): 367 Python unit/API tests, 20 PostgreSQL integration tests and 17 Playwright E2E tests. Dashboard lint/build and Python/npm dependency audits passed; both Vercel status checks succeeded. Warnings remain: Starlette/httpx test-client deprecation and pytest session-fixture deprecation. They did not fail the run. Hosted scheme listing/filter/detail acceptance has not been performed as part of this CI run.


## Day 10 hosted acceptance follow-up (31 December 2026)

The current Playwright scheme test verifies `6 results` initially, `3 results` for Debit and Credit, `2 results` for each network, and `1 result` for CREDIT + RUPAY, then checks RuPay Credit detail fields and Close behavior. Exact-HEAD CI #452 passed the 17-test E2E suite. The hosted browser session confirmed the filtered card sets and detail panel, but reported the result counter remaining at `6 results`. Because the current React source derives the counter from `visible.length` and CI assertions pass, do not mark this observation as a confirmed implementation defect; reproduce with direct browser DOM/DevTools instrumentation before changing the logic.


## Day 11 payment-scheme domain-boundary audit (31 December 2026)

The Day 11 review was a contract-to-implementation audit, not a new runtime feature. It checked the scheme SQLAlchemy model and constraints, read-only list/detail routes, card/transaction persistence shape, payment service boundary, existing API/privilege tests and dashboard coverage.

Confirmed invariants:
- Scheme catalogue access is read-only through the API and for the runtime database role.
- No card or transaction foreign key points to a scheme profile; no merchant-to-scheme relation exists.
- Payment execution does not consume configuration.transaction_types; catalogue capability metadata does not gate authorization, capture, settlement or refund.
- No scheme selection, network routing or live network adapter is implemented.

No additional automated test was added because the intended behavior is the absence of scheme-driven payment behavior, and no implementation change was made. Existing read-only API, database privilege and Playwright catalogue tests remain the regression gate. If a future requirement adds scheme-based eligibility or routing, add explicit positive and negative compatibility tests, unknown/inactive profile behavior, and persistence/transaction invariants before enabling it. Do not treat descriptive catalogue metadata as runtime coverage.


## Day 12 scheme compatibility test requirements

No new runtime behavior was introduced, so no test was added merely to assert an invented compatibility policy. Existing catalogue read/filter/detail, response validation and runtime-role SELECT-only tests remain the applicable regression suite.

Before future compatibility enforcement is implemented, tests must cover explicit profile selection, card network/type mismatch, merchant eligibility, region missing/conflict, inactive/unknown profiles, operation-specific semantics (authorization, capture, settlement, refund, reversal and authorization hold), stable pre-mutation errors, unchanged balances and transaction/audit/outbox/idempotency state on rejection, same-key replay, conflicting-key reuse, concurrent profile lifecycle changes, and scenario snapshot/replay behavior. The exact minimum matrix is recorded in [Payment Scheme Integration Requirements](PAYMENT_SCHEME_INTEGRATION_REQUIREMENTS.md).

Day 12 is a documentation-only design checkpoint. CI verification of the documentation commit is still required; no new test counts are claimed here.


## Days 13–17 transaction lifecycle regression additions

Three PostgreSQL integration tests extend `tests/api/test_transaction_atomicity.py`:

- Concurrent partial captures that individually and cumulatively fit the authorization both commit, and the persisted captured total equals the sum of the two captures.
- Capture racing settlement: capture must commit; settlement may reject if it observes the pre-capture state or may commit after capture. The final transaction status, settled amount and event history must agree.
- Settlement racing refund: settlement must commit; refund may reject if it observes the pre-settlement state or may commit after settlement. The final refund amount, status and event history must agree.

The tests use separate PostgreSQL sessions and the shared bounded concurrency harness. They do not rely on arbitrary sleeps or assert a deterministic winner. Existing tests continue to cover concurrent authorization overdraw prevention, competing over-limit captures/refunds, concurrent duplicate idempotency requests for each payment operation, rollback on injected authorization/capture persistence failures, request validation and lifecycle constraints.

The balance model is not considered resolved by these tests. Current behavior deducts the authorization amount from `Card.balance`, does not release an uncaptured remainder, and does not credit refunds back to the card. Tests must not encode a guessed accounting rule. A future balance-model decision should add explicit tests for holds, release/reversal, partial capture, refunds, audit records and retry/concurrency interactions.

Exact-HEAD CI is the verification gate. Test totals must be reported only from the run associated with the final commit SHA.
