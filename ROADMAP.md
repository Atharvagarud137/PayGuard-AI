# PayGuard-AI: Complete Project Roadmap

> **Living project roadmap. Last consolidated: 30 December 2026.** This document brings together the project's product direction, implementation history, current state, outstanding engineering work, release gates and build-in-public schedule. It is the primary navigation point for what has been completed and what should happen next. It does not replace detailed architecture, API, test, deployment or ADR documents; those remain the source of truth for implementation contracts.

## 1. Product vision

PayGuard-AI is a **synthetic Payment Integration Reliability Lab**. It gives engineers a controlled environment to exercise payment lifecycle behavior, inject deterministic failures, test idempotency and concurrency, simulate webhook delivery, and inspect persisted evidence.

The goal is not to process payments. The goal is to make payment behavior easier to test, reproduce, inspect and reason about before integrating or relying on a payment system.

### Product principles

1. **Deterministic first, AI assisted later.** Financial and lifecycle correctness must be grounded in explicit business rules and verifiable evidence. AI may later summarize evidence or suggest hypotheses, but it must not decide payment outcomes or silently mutate financial state.
2. **Domain correctness before architectural complexity.** Keep the modular monolith until concrete requirements justify a service split.
3. **Evidence over status messages.** Persist step outcomes, assertions, event timelines, report payloads and replay metadata.
4. **Test invariants, not just happy paths.** Cover atomicity, idempotency, concurrency, lifecycle transitions, authorization and failure recovery.
5. **Synthetic data only.** Do not accept real PAN, CVV/CVC, payment credentials or production transaction data.
6. **Honest release claims.** A passing CI run is evidence for the tested commit and environment, not proof of production readiness or universal correctness.

### Explicit non-goals

- Payment processing, acquiring, settlement with real financial institutions, or live Visa/Mastercard/RuPay network connectivity.
- PCI DSS certification or compliance claims.
- Production card data or real customer/merchant information.
- Universal exactly-once delivery or universal correctness guarantees.
- Arbitrary executable scenario definitions or untrusted user-supplied code execution.
- AI-controlled payment mutations.
- Premature microservices, Kubernetes or production-grade multi-tenant SaaS claims.

## 2. Current project snapshot

### Product capabilities implemented

- Synthetic payment lifecycle: authorization, capture (including supported partial capture), settlement and full/partial refunds.
- Decimal-based monetary handling and persisted lifecycle events.
- PostgreSQL-backed cards, transactions, lifecycle events, audit records and idempotency records.
- Idempotency-key replay for supported payment operations; conflicting payload reuse returns HTTP 409.
- PostgreSQL advisory locks for idempotency coordination and row-level locking for selected lifecycle mutations.
- Append-only, hash-linked audit history with integrity verification, within documented database-owner limitations.
- Controlled authorization failure injection at `PRE_MUTATION`, `PRE_COMMIT` and `POST_COMMIT_RESPONSE_LOSS` stages in development/test. The post-commit HTTP 504 is a synthetic ambiguous-outcome surrogate, not a literal TCP disconnect or process crash.
- Durable scenario definitions, immutable versions, frozen run snapshots, deterministic caller-injected execution handlers, assertions, persisted step evidence, ordered timelines, reports and replay metadata.
- Webhook event/outbox model, worker dispatch, bounded retries/backoff, dead-letter transition, ordering controls and synthetic HMAC signing/verification. Delivery is at-least-once; consumers still need idempotent handling.
- Dashboard overview, transactions, cards, merchants, payment schemes, scenario library and scenario-run/evidence workflows.
- Synthetic card issuance validation: trimmed nonblank cardholder names (maximum 255 characters), configured networks, finite positive two-decimal balances, exact valid non-past `YYYY-MM-DD` expiry dates, and rejection of undeclared PAN/CVV/CVC fields. The dashboard mirrors these constraints with required controls, a local-date expiry minimum and two-decimal balance step.
- CLI commands for listing, inspecting, running, replaying and exporting scenarios. Run/replay require an explicitly supplied handler factory.
- Local Docker Compose stack and Vercel-hosted dashboard/API arrangement.

### Technology and architecture

| Layer | Current technology / design |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, Uvicorn |
| Persistence | PostgreSQL 16, SQLAlchemy 2, psycopg 3 |
| Migrations | Alembic; latest documented migration head is revision 013 |
| Frontend | React 19, TypeScript 6, Vite 8 |
| Testing | pytest, HTTPX, PostgreSQL integration tests, Playwright Chromium |
| CI | GitHub Actions; Python/API, dashboard E2E, dependency audit jobs |
| Hosting | Vercel dashboard and FastAPI backend; Neon PostgreSQL |
| Local development | Docker Compose |

The architecture is a modular monolith: dashboard → FastAPI → domain/services → repositories → PostgreSQL. The dashboard does not access PostgreSQL directly. The hosted dashboard uses a same-origin `/api/backend/*` proxy; the Vercel server-side proxy attaches `X-API-Key` from server-only environment variables. Never put service keys in `VITE_*` variables.

The database migration-owner role is separate from the least-privilege runtime role. Migrations use the migration URL; the running API uses the restricted runtime database URL. Do not run migrations on Vercel request startup.

### Latest detailed verification evidence recorded

GitHub Actions run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928) passed:
- 356 Python unit/API tests.
- 20 PostgreSQL integration tests.
- 15 Playwright E2E tests.
- Dashboard lint and production build.
- Python and JavaScript dependency audits.

That is **391 tests** across the reported suites. The subsequent full CI run [#383](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686301083) passed all three required jobs, although detailed test counts were not available from its job metadata.

**Verification caveat:** these are the last detailed test counts recorded in the documentation. They do not automatically certify later documentation commits or hosted mutations. Before treating the current `main` HEAD as verified, check the CI run and Vercel checks for the exact current commit. Current exact-HEAD verification is recorded in the Day 10 verification addendum below; later documentation commits still require their own exact-HEAD check.

## 3. Project history and completed roadmap

The original 30-day reliability-lab track ran from 20 November to 23 December 2026. It is complete. The following summary records the intended scope and resulting capability, not a claim that every historical acceptance criterion was independently re-run locally.

### Foundation and scenario engine: Days 1–10

| Day | Focus | Result |
|---|---|---|
| 1 | Baseline audit | Repository, tests, security and release baseline reviewed. |
| 2 | Product pivot and scope | Product reframed as a synthetic Payment Integration Reliability Lab; non-goals and safety boundaries documented. |
| 3 | Scenario domain model | Typed scenario, step, assertion, run and result schemas with validation. |
| 4 | Storage design | Scenario storage ADR; immutable version and evidence model defined. |
| 5 | Scenario persistence | PostgreSQL persistence for definitions, versions and run records. |
| 6 | Deterministic runner | Ordered execution through caller-injected handlers; dependency skips and independent-step continuation. |
| 7 | Assertions | Deterministic assertion registry and run finalization. |
| 8 | Timeline and evidence | Persisted step/assertion evidence, event timeline and evidence APIs. |
| 9 | Report artifacts | Versioned JSON reports and schema endpoint, with redaction of exception details. |
| 10 | Replay | Replay metadata and frozen-snapshot replay creation; reproducibility tests with fixed handlers and clock. |

### Failure, retry, webhook and concurrency reliability: Days 11–25

| Day | Focus | Result |
|---|---|---|
| 11 | Failure-injection design | Stage-aware failure contract documented in ADR-002. |
| 12 | Post-commit response loss | Authorization mutation and response record commit before synthetic response-loss/504 behavior. |
| 13 | Retry scenario | Same-key retry and replay behavior tested through scenario handlers and persisted evidence. |
| 14 | Conflicting retry | Same idempotency key with a different request fingerprint returns conflict without a second mutation. |
| 15 | Ambiguous outcomes | Stage semantics distinguish pre-mutation, pre-commit and post-commit response-loss cases. |
| 16 | Recovery seam | Controlled test seam and rollback/recovery coverage; no unsafe production process-kill hook. |
| 17 | Webhook event model | Event envelopes, delivery records and lifecycle model. |
| 18 | Atomic outbox | Payment event/outbox persistence within supported transaction boundaries. |
| 19 | Webhook worker | Worker dispatch and configurable local receiver. |
| 20 | Retry policy | Bounded exponential backoff, due-time selection, maximum attempts and dead-letter transition. |
| 21 | Webhook fault scenarios | Duplicate, delayed and failed delivery controls and tests. |
| 22 | Ordering and signature | Out-of-order delivery coverage and synthetic HMAC signing/verification. |
| 23 | Concurrency harness | Reusable indexed worker runner, bounded synchronization and Event-coordinated race staging. |
| 24 | Idempotency races | Concurrent duplicate/conflicting-key scenarios with persisted invariant checks. |
| 25 | Lifecycle races | Concurrent capture/refund and lifecycle invariant coverage using independent PostgreSQL sessions. |

### Evidence, dashboard, local stack and release: Days 26–30

| Day | Focus | Result |
|---|---|---|
| 26 | Evidence/report and dashboard overview | Failure classification from stored evidence, reproduction metadata, run summaries and report presentation. Classification is evidence categorization, not AI root-cause analysis. |
| 27 | CLI and scenario library | CLI list/show/run/replay/export; scenario library, version inspection and accessible navigation. |
| 28 | Sample integration and run UI | Fixed synthetic sample merchant, run workflow, persisted evidence, ordered timeline and report inspection. |
| 29 | UX, Compose and deployment | Responsive dashboard polish, loading/empty/error states, Docker Compose and deployment documentation. Fresh-start local Compose acceptance was not independently confirmed in the historical closeout. |
| 30 | Release/readiness | Documentation, demo walkthrough, security review and release decision. |

The 30-day plan's original release decision was **no-go for public/production payment use** and **go for a controlled synthetic-data portfolio demonstration**, subject to the documented limitations. Later Vercel/Neon deployment work improved the hosted demo topology but did not remove the production blockers.

### Subsequent product work after the 30-day plan

The following work extended the application without reopening or renumbering the original 30 days:

- Merchant management: create, edit, list, search/filter and ACTIVE/INACTIVE/SUSPENDED status persistence, introduced through migration 010.
- Card lifecycle and card-management workflows, including protected card endpoints, masked identifiers, expiry handling and Playwright coverage.
- India-first read-only payment scheme catalogue, introduced through migration 011, with Visa Debit/Credit, Mastercard Debit/Credit and RuPay Debit/Credit synthetic profiles.
- Transaction lifecycle integrity follow-up through migration 013.
- Card detail and transaction-derived merchant activity. A card may transact with multiple merchants; merchant association is on the transaction, not a permanent card-to-merchant ownership relation.
- Dashboard/API proxy and Vercel/Neon deployment improvements.
- Documentation reconciliation across 19 Markdown files, plus this consolidated roadmap.

### Historical implementation evolution

Earlier project work began with a smaller API and in-memory state. An August 2026 checkpoint recorded 64 passing tests across API, state-machine and PaymentService suites. Later work introduced PostgreSQL persistence, request-scoped sessions, transaction boundaries, migration/runtime role separation, idempotency locks, row-level locking and audit history. These early test counts are historical checkpoints and must not be added to the current 391-test baseline.

## 4. Current state and open decisions

The Days 1–8 coverage audit and later implementation updates identify the following as the main known follow-ups.

### Open work items

| ID | Priority | Work item | Why it matters | Acceptance evidence |
|---|---|---|---|---|
| PG-01 | P0 | Verify exact current `main` CI and Vercel status | Documentation commits occurred after the last detailed test-count baseline. | All required CI jobs and both Vercel checks succeed for the exact HEAD; record commit SHA and run links. |
| PG-02 | P1 | Wire merchant detail UI to the merchant detail API | The current detail panel has been documented as using list data rather than fetching the individual merchant endpoint. | Browser test confirms selecting a merchant fetches and renders its detail endpoint; loading/error/not-found states covered. |
| PG-03 | P1 | Decide merchant existence/status authorization policy | Current authorization requires a nonblank merchant ID but does not enforce a matching ACTIVE merchant record. | Explicit product/domain decision for unknown, INACTIVE and SUSPENDED merchants; API tests cover allow/deny behavior and no unintended mutation. |
| PG-04 | P1 | Verify hosted payment lifecycle workflows | CI and deployment status alone do not prove complete hosted behavior. | **User-confirmed passed** for hosted transaction workflows with controlled synthetic records; detailed transaction-by-transaction evidence was not supplied. |
| PG-05 | P1 | Verify hosted card, merchant and scheme workflows | Latest code paths need end-to-end validation through the deployed proxy and database. | Hosted merchant create/edit/persistence **user-confirmed passed**. Hosted scheme listing/filter/detail **read-only browser-verified**; result-counter discrepancy remains under reconciliation. Hosted card workflows remain separately unverified. |
| PG-06 | P2 | Add merchant detail and authorization regression coverage | Protect the resolved policy and UI/API contract. | Unit/API/integration/E2E tests pass in CI. |
| PG-07 | P2 | Review payment-scheme domain boundaries | Scheme profiles are synthetic capabilities, not real network rules or integrations. | **Reviewed and documented.** Keep catalogue read-only; do not add merchant-to-scheme links or write APIs until concrete eligibility/routing requirements are approved. |
| PG-08 | P2 | Webhook operational recovery | Stale `in_progress` delivery recovery and automated dead-letter redrive remain future work. | Safe lease/timeout recovery, bounded redrive, duplicate safety and durable audit/evidence tests. |
| PG-09 | P2 | Observability and performance baseline | Production-grade metrics/tracing and systematic latency/load evidence are not established. | Structured operational metrics/logging, request correlation, latency baseline and bounded load tests in a controlled environment. |
| PG-10 | P3 | AI-assisted evidence analysis | AI RCA and test generation are future goals, not implemented capabilities. | Offline evaluation set, grounded citations to evidence, abstention for insufficient data, hallucination/unsupported-claim measurements and human review. |
| PG-11 | P2 | Dashboard notification centre | The header's diamond control is currently a non-functional Notifications placeholder; the roadmap has observability and event evidence but no user-facing notification workflow. | A persisted, deduplicated notification feed for payment failures, webhook delivery failures/dead-letter events, scenario-run outcomes and actionable system warnings; accessible dropdown/panel; read/unread state; history; severity and timestamps; safe redaction; API/UI/E2E coverage. |

### Domain decisions that must remain explicit

1. **Card/merchant relationship:** do not add a permanent card-to-merchant ownership relation. Merchant association is transaction-level.
2. **Merchant authorization:** decide whether unknown merchants are permitted and whether INACTIVE/SUSPENDED merchants block new authorizations. Do not silently invent policy.
3. **Card expiry:** parse current ISO dates and supported legacy persisted formats; expiry is derived, not manually assigned. Expired cards cannot be reactivated.
4. **Payment schemes:** the six catalogue rows are synthetic product-level capability profiles. They are not network certifications, network rule engines or live integrations. UPI remains a separate payment method, not a card-network transaction type.
5. **Failure injection:** retain stage-specific semantics. The synthetic post-commit 504 is not a literal network disconnect.
6. **Webhook delivery:** at-least-once delivery; consumers must be idempotent. Do not claim exactly-once delivery.
7. **Scenario execution:** definitions remain declarative and runner handlers caller-injected. Do not expose arbitrary code execution.

## 5. Updated active engineering roadmap

The original 30 days are closed. The following is the active post-roadmap sequence. Work is gated: do not begin the next feature while the current acceptance gate is failing or unverified.

### Active 40-day product roadmap

The active 40-day product track began on 25 December 2026 and is separate from the historical 30-day scenario-reliability plan above. The original 30-day plan remains closed and is not renumbered.

| Day / range | Focus | Status |
|---|---|---|
| Days 1–5 | Repository baseline, product/domain review and merchant foundation | Completed in prior checkpoints; see the implementation and CI evidence recorded in the project history. |
| Day 6 | Card listing, card details and transaction-derived merchant activity | Complete. Commit `f771cb6d990e64b031f96cb43a020b0a1552b208`; CI run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928) passed 356 Python unit/API tests, 20 PostgreSQL integration tests and 15 Playwright E2E tests. |
| Day 7 | Synthetic card creation and validation | **Complete.** Implementation commit [`4af2f56`](https://github.com/Atharvagarud137/PayGuard-AI/commit/4af2f5691895c93b9d9ba9cd8e62893d0ec2ebcd); CI [#397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574) passed 363 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests, plus lint/build and dependency audits. Both Vercel checks passed. A read-only hosted smoke test passed for dashboard load and form attributes; no hosted card was created. |
| Day 8 | Card lifecycle consistency and expiry projection | **Complete.** List/detail expiry projection and dashboard ACTIVE ↔ INACTIVE E2E regression; exact-commit CI #413 and both Vercel checks passed. |
| Day 9 | Card expiry boundary and read-only lifecycle regression | **Complete.** Expiry boundary/read-only API regressions passed in exact-commit CI #426; both Vercel checks passed. Six hosted dashboard acceptance checks were subsequently user-confirmed as passed; see hosted acceptance update below. |
| Day 10 | Payment-scheme catalogue verification and regression hardening | **Complete with one hosted observation under reconciliation.** A read-only hosted browser session on 31 December confirmed all six profiles, correct card-type/network/combined filtering and RuPay Credit detail rendering. A post-deployment browser automation pass reported that the visible result counter remained at `6 results` while the filtered card grid changed. The counter is derived from `visible.length` in React, and the current Playwright test asserts `6`, `3`, `2` and `1` result counts; exact-HEAD CI #452 passed. Treat the hosted counter discrepancy as unconfirmed until reproduced with direct browser instrumentation. Hosted DevTools console/network and tablet/mobile checks were not available. |\n| Day 11 | Scheme-domain decisions and integration-boundary audit | **Complete.** Catalogue remains descriptive/read-only; no scheme foreign key, merchant-scheme relation, eligibility enforcement or routing. Exact-HEAD CI #459 passed all required jobs and both Vercel checks for `cd129b15c298eea32844e1790f7b98d0622cdf2a`. |
| Day 12 | Scheme integration requirements and transaction compatibility decisions | **Complete (documentation-only).** Defined the future selection, compatibility, lifecycle, operation-mapping, rejection, atomicity/idempotency and evidence/replay requirements. No runtime enforcement or migration. |\n| Days 13–17 | Transaction lifecycle reliability hardening | **Complete and exact-HEAD verified.** Regression additions are included in `main`; CI run [#480](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/53137628849) passed all three required jobs on `0a07b9a1ea892a6a929492436f0332c74ffb8c66`, and both Vercel checks succeeded for that same SHA. |
| Day 18 | Audit, webhook and observability baseline | **Formalized; planned for 2 January 2027.** See the Day 18 execution plan below. |
| Days 19–20 | Webhook recovery and controlled redrive | Planned; dependent on the Day 18 audit and delivery-state baseline. |
| Days 21–27 | Security hardening | Planned. |
| Days 28–32 | AI foundation for evidence analysis | Planned; deterministic payment behavior remains authoritative. |
| Days 33–36 | Advanced AI capabilities and evaluation | Planned; no AI payment mutation. |
| Days 37–40 | End-to-end integration, notification centre, verification and release | Planned. Notification Centre is explicitly included in this final phase; see Phase F below. |

#### Day 7 implementation record

- **Input contract:** cardholder name is trimmed, nonblank and limited to 255 characters; network must be `VISA`, `MASTERCARD` or `GENERIC`; initial balance must be finite, positive and no more than two decimal places.
- **Expiry contract:** card creation accepts only exact `YYYY-MM-DD` strings that represent a real calendar date and are not in the past. The shared expiry parser continues to support legacy `MM/YYYY` and `MM/YY` values for previously stored records; this does not widen the new-card request contract.
- **Synthetic-data boundary:** request models reject undeclared fields, including PAN/CVV/CVC. The UI has no PAN/card-number/CVV/CVC inputs. Card identifiers remain generated and masked synthetic values.
- **Dashboard validation:** required controls, a dynamic local-date minimum on expiry, and a positive balance field with `min=0.01` and `step=0.01`; client-side validation also rejects blank names, malformed amounts and past dates.
- **Regression evidence:** new API tests cover name trimming/blank/length, noncanonical and impossible expiry dates, over-precision balances and forbidden PAN/CVV input. A Playwright test covers whitespace-only cardholder rejection.
- **Hosted smoke test (30 December 2026):** dashboard and Cards page loaded; issue form showed all four allowed fields; expiry `min=2026-12-30`; balance `step=0.01`; no sensitive card-data inputs. The test was read-only and did not submit a card.
- **Documentation reconciliation:** the Day 7 contract and evidence were propagated to `README.md`, `docs/API_SPEC.md`, `docs/API_UI_COVERAGE.md`, `docs/TEST_STRATEGY.md`, `docs/PRD.md` and `docs/RELEASE_READINESS.md` in documentation commit `673f51e611d5806ccedee2dc4a27ec6c8d1bad9b`.
- **Limitations:** hosted card-creation write persistence was not exercised. Existing demo records include a far-future expiry value; no maximum expiry horizon has been specified, so no arbitrary upper bound was introduced.

#### Day 8 card lifecycle consistency

- Existing lifecycle behavior was reviewed rather than reimplemented: cards support ACTIVE/INACTIVE transitions; EXPIRED is derived and cannot be set manually; expired cards cannot be reactivated; authorization checks card status and expiry.
- A read-path inconsistency was fixed: `GET /api/v1/cards` now applies the same derived expiry status as `GET /api/v1/cards/{card_id}`. Expired cards therefore display as `EXPIRED` in list and detail views, including when their stored status is INACTIVE.
- The derived status is a response projection only. GET requests do not persist a status update to PostgreSQL.
- API regressions cover expired list results and verify that a detail read does not mutate the stored status.
- **Verified:** exact-commit CI run #413 passed all three required jobs and both Vercel checks succeeded for commit `f3cba9a988e06f4f817e469f8f25fbe35c189a40`. Day 8 is complete.


### Phase A — Establish a trustworthy current baseline

**Priority: P0. Do this first.**

1. Confirm the latest `main` commit and working tree state.
2. Check the exact-HEAD GitHub Actions workflow, including Python/API, PostgreSQL integration, Playwright E2E, dashboard lint/build and dependency audits.
3. Check both Vercel project deployment statuses for the same commit.
4. If CI fails, inspect logs, fix the cause, rerun and record evidence. Do not rely on an older successful run.
5. If deployment checks succeed, perform read-only hosted checks first: dashboard load, same-origin proxy health, protected API behavior and database-backed reads.
6. Record a baseline note with exact commit SHA, run IDs, deployment state, test counts and any unverified hosted workflows.

**Exit criteria:** exact-HEAD CI and deployment statuses are known and successful, or a specific blocker is documented. No new feature work begins before this gate is resolved.

### Phase B — Close merchant detail and authorization semantics

**Priority: P1.**

1. Connect the merchant detail panel to the dedicated merchant detail endpoint.
2. Add loading, error, not-found and retry states without falling back silently to stale list data.
3. Decide and document merchant authorization policy for:
   - Unknown merchant ID.
   - ACTIVE merchant.
   - INACTIVE merchant.
   - SUSPENDED merchant.
4. Implement only the approved policy in the payment authorization path.
5. Add API, PostgreSQL integration and Playwright tests for the selected behavior.
6. Update API specification, API-to-UI coverage, architecture notes and README if user-visible behavior changes.

**Exit criteria:** merchant detail is fetched from its endpoint; authorization behavior is explicit and regression-tested; CI passes.

### Phase C — Hosted end-to-end payment acceptance

**Priority: P1.**

Run a controlled test plan against the deployed Vercel/Neon synthetic environment. Use only synthetic cards, merchants, IDs and amounts.

1. Dashboard and proxy health.
2. Authorization success and insufficient-funds decline.
3. Full and partial capture.
4. Settlement and invalid transition rejection.
5. Full and partial refund; refund totals and remaining refundable amount.
6. Invalid amounts and lifecycle transitions.
7. Same-key idempotent replay and conflicting-payload rejection.
8. Transaction history, lifecycle events and dashboard totals.
9. Card masking, expiry and deactivate/reactivate restrictions.
10. Merchant create/read/update/status and transaction-derived card merchant activity.
11. Payment scheme list/detail/filter behavior and read-only configuration boundary.
12. Scenario execution, evidence, report and replay workflows.
13. Check logs and database state for unexpected errors or inconsistent persisted values.

Use a disposable synthetic record set and record created IDs. Do not run destructive reset operations against shared data. Do not claim a hosted path was tested unless it was actually exercised.

**Exit criteria:** a written hosted acceptance record lists each case as passed, failed, blocked or not run, with evidence. Failures are fixed and rechecked before public demonstration claims are updated.

### Phase D — Reliability and operations hardening

**Priority: P2.**

1. Webhook stale-`in_progress` recovery with bounded lease/timeout semantics.
2. Safe dead-letter inspection and explicit redrive, preserving delivery history and duplicate safety.
3. More failure/restart tests for worker recovery and pending jobs.
4. Structured logs with request, transaction, scenario-run and webhook-delivery correlation identifiers.
5. Basic operational metrics for request outcomes, lifecycle failures, scenario runs and webhook attempts.
6. Bounded performance tests for key read/write paths and database connection behavior under the Vercel/Neon topology.
7. Review backup/restore process and document an actual restore drill before making recovery claims.
8. Review rate limiting, key rotation/revocation, secret management, CORS, abuse controls and deployment configuration. These are not solved merely by hiding a shared API key in a proxy.

**Exit criteria:** each new control has tests and evidence; operational gaps remain explicitly documented; no unsupported production-readiness claim is introduced.

### Phase F — Dashboard notification centre (Days 37–40)

**Priority: P2.** Deliver the notification experience as part of the existing final integration and release phase; do not extend the 40-day track without a separate decision.

The header's diamond control is labelled **Notifications** in the current React component but has no click handler or notification behavior. Replace the placeholder with a functional, accessible notification centre backed by real application evidence.

#### Scope and source events

1. Payment failures: surface failed/declined lifecycle outcomes where the existing domain contract identifies them as failures. Do not classify ordinary business declines as infrastructure incidents without an explicit severity rule.
2. Webhook delivery failures: surface terminal/dead-letter outcomes and meaningful delivery failure states. Preserve the existing at-least-once semantics; do not imply a notification means the receiver did not process the event.
3. Scenario-run outcomes: notify on completed success and failure, linking to the persisted run/evidence view.
4. System warnings: surface only actionable, evidence-backed warnings from existing health/operational signals. Do not invent a monitoring signal or claim continuous monitoring where none exists.

#### Functional requirements

- Make the diamond header control open and close a keyboard-accessible notification panel or dropdown, with a clear empty state and an unread indicator/count.
- Show notification title/message, severity, source/category, creation time and a safe link to the relevant transaction, webhook delivery, scenario run or system view where one exists.
- Persist notification history and read/unread state if the agreed user/account model supports it. Until user identity and multi-user authorization are implemented, document the single-demo-user limitation and do not imply per-user isolation.
- Deduplicate repeated delivery/retry signals using stable source identifiers and a defined event key; a retry must not create a flood of indistinguishable alerts.
- Define retention and cleanup behavior before implementation. Avoid unbounded history growth.
- Keep notification content minimal and redacted: never include PAN, CVV/CVC, credentials, raw webhook payloads, full request bodies or secrets.
- Use existing persisted lifecycle, scenario and webhook evidence as the source of truth. Do not derive alerts from transient frontend toast messages or browser-only state.
- Distinguish informational completion notifications from warnings and failures. Severity mapping must be documented and tested.

#### Day allocation

| Day | Focus | Expected result |
|---|---|---|
| 37 | Event inventory, domain contract and persistence design | Map existing payment, webhook, scenario-run and system-health sources; define notification event schema, deduplication key, severity mapping, retention and current single-user assumptions. Record an ADR before adding schema or migration. |
| 38 | Notification generation and API | Generate notifications from durable source events without breaking source transactions; provide bounded list, unread count and read-state API behavior; cover idempotency and duplicate delivery/retry cases. |
| 39 | Header control and notification panel | Replace the diamond placeholder with an accessible panel, unread indicator, loading/empty/error states, timestamps, severity labels and safe deep links. |
| 40 | Integration, verification and release closeout | Add API, persistence, security/redaction and Playwright coverage; verify payment, webhook and scenario notifications end-to-end; update README, API/UI coverage, test strategy and release documentation; pass exact-HEAD CI and both Vercel checks. |

#### Acceptance criteria

- [ ] Header notification control opens/closes a working panel and is keyboard accessible.
- [ ] Payment failure, webhook terminal failure, scenario success/failure and approved system warning sources are covered.
- [ ] Notifications persist with stable IDs, timestamps, severity, category and safe target references.
- [ ] Unread count and read/unread transitions work and survive refresh within the documented demo-user model.
- [ ] Duplicate source events and webhook retries do not create duplicate notification rows.
- [ ] Retention/cleanup is bounded and documented.
- [ ] Notification content and logs are redacted; no sensitive payment data, credentials or raw payloads are exposed.
- [ ] API, database, UI and Playwright tests cover normal, duplicate, empty, failure and authorization/error paths.
- [ ] Exact-HEAD CI and both Vercel checks pass; hosted behavior is separately exercised and recorded.

#### Explicit non-goals

- Email, SMS, push, Slack or third-party notification delivery.
- Claims of real-time monitoring or production incident response without supporting infrastructure.
- Multi-user inbox isolation before authentication, RBAC and tenant boundaries exist.
- Treating every declined synthetic authorization as a system incident.
- Creating notifications from unverified AI hypotheses or transient UI-only events.

**Exit:** the diamond control is a functional, evidence-backed notification centre for the controlled synthetic demo, with documented single-user and monitoring limitations. This does not make PayGuard-AI production-ready.

### Phase E — AI-assisted evidence intelligence

**Priority: P3. Only after deterministic and operational foundations are stable.**

1. Define a bounded input contract from sanitized persisted scenario evidence, assertion outcomes, timelines and reports.
2. Build evidence-grounded failure summaries with links/references to the exact records used.
3. Produce candidate failure categories and hypotheses marked as unverified.
4. Suggest declarative test scenarios, never executable code; validate suggestions against the existing schema and safety constraints before any execution.
5. Create a curated evaluation set of known scenarios and expected findings.
6. Measure unsupported claims, missed findings, classification accuracy and abstention behavior.
7. Require human review. AI output must never override deterministic assertions or mutate payment state.

**Exit criteria:** reproducible evaluation results and clear limitations are documented. AI is an assistant to engineering analysis, not an authority on financial correctness.

### Delivery cadence and engineering workflow

- Keep each work item small enough for a focused implementation and review session.
- The user's previously stated project-work capacity was approximately 2–3 hours on weekdays and 3–5 hours on weekends; use this as a planning constraint unless updated.
- Before editing, inspect current `main`, relevant source/tests/docs and exact CI state.
- Preserve direct-to-`main` workflow only where repository permissions and the user's current instruction allow it; use expected-head checks and never overwrite concurrent changes.
- Implement tests with the behavior, not as a later afterthought.
- Run focused tests locally when practical, then require CI for the exact commit.
- Update relevant docs and README after material changes.
- Record actual commit, CI run, deployment state and remaining limitations.
- Never treat a deployment status check as proof of end-to-end hosted acceptance.

## 6. LinkedIn build-in-public schedule

The first two posts are published. The schedule below is part of the project roadmap and should track the engineering story without turning LinkedIn into a stream of repetitive feature announcements.

| Post | Date | Theme | Main story | Status |
|---|---|---|---|---|
| 1 | 24 December 2026 | Introducing PayGuard-AI | Product vision, deterministic-first approach, architecture, stack, test evidence and synthetic-data boundary. | Published: [Post 1](https://lnkd.in/p/dJAsCE2a) |
| 2 | 30 December 2026 | From architecture to working payment operations | Merchant management, transaction visibility, payment operations, scenario evidence and integration lessons. | Published: [Post 2](https://lnkd.in/p/gpGXs2iK) |
| 3 | 3 January 2027 | Payment-domain modelling decisions | Explain why merchant association belongs to a transaction, not permanent card ownership; show transaction-derived merchant activity and regression coverage. | Planned |
| 4 | 8 January 2027 | Reliability engineering under failure | Focus on one concrete example: idempotency, ambiguous outcomes, stage-aware failure injection, webhook retries or concurrency. Use verified behavior and evidence. | Planned |
| 5 | 14 January 2027 | End-to-end product walkthrough | Demonstrate a complete synthetic workflow, persisted evidence, current architecture and honest limitations. | Planned |

### LinkedIn publishing rules

- Dates are targets, not automatic publication actions. The user reviews and publishes every post; do not publish or schedule without explicit authorization.
- Keep roughly 4–6 days between posts. If implementation or verification slips, move the post rather than announcing unfinished work.
- Give each post one main engineering idea. Avoid repeating the project introduction or long feature inventories.
- Prefer genuine dashboard screenshots, a focused architecture diagram or a test/evidence visual. Remove secrets, credentials, personal data and production-looking payment details.
- Verify the exact commit, CI run and deployment state before including test counts, security claims or hosted-demo claims.
- State the synthetic-data and non-production boundary clearly.
- After publication, add the actual URL/date and use meaningful technical feedback to shape the next post. Do not invent engagement metrics.

## 7. Release and security gates

The current product is suitable for a **controlled synthetic-data portfolio demonstration**, not public or production payment use.

Before any broader release consideration, the following remain necessary:
- User identity, authorization, RBAC and tenant isolation.
- Stronger key lifecycle, rotation and revocation.
- Rate limiting, abuse protection and deployment network controls.
- Production-grade metrics, tracing, alerting and incident response.
- Verified backup/restore and recovery procedures.
- Webhook worker recovery and controlled redrive.
- Performance and load evidence for the actual deployment topology.
- Security review and threat modelling.
- Independent review of data handling and regulatory obligations.

A Vercel proxy that adds a shared service key is not user authentication. A passing CI suite is not a penetration test. A synthetic payment catalogue is not a network integration. Keep these distinctions visible in docs and public posts.

## 8. Key documentation and evidence

| Document | Purpose |
|---|---|
| [README](README.md) | Project overview, quick start, demo and high-level scope |
| [30-day reliability roadmap](docs/ROADMAP_30_DAY_RELIABILITY_LAB.md) | Historical day-by-day plan and checkpoint evidence |
| [Days 1–8 coverage audit](docs/ROADMAP_DAYS_01_08_COVERAGE_AUDIT.md) | Current card/merchant implementation audit and remaining integration gaps |
| [Architecture](docs/ARCHITECTURE.md) | Component boundaries, persistence, security and deployment design |
| [PRD](docs/PRD.md) | Product scope and requirements |
| [API specification](docs/API_SPEC.md) | Endpoint contracts |
| [API/UI coverage](docs/API_UI_COVERAGE.md) | Mapping of API routes to dashboard workflows |
| [Scenario domain model](docs/SCENARIO_DOMAIN_MODEL.md) | Scenario schemas, execution, assertions, evidence and replay |
| [Test strategy](docs/TEST_STRATEGY.md) | Test layers, invariants and CI |
| [Release readiness](docs/RELEASE_READINESS.md) | Current release decision and known blockers |
| [Demo walkthrough](docs/DEMO_WALKTHROUGH.md) | Synthetic demo instructions |
| [Vercel backend deployment](docs/VERCEL_BACKEND_DEPLOYMENT.md) | Vercel API/dashboard and Neon deployment topology |
| [Payment scheme rules](docs/PAYMENT_SCHEME_CATALOGUE_RULES.md) | Catalogue boundaries and product-profile rules |
| [ADR-001](docs/ADR-001-scenario-storage.md) | Scenario storage decision |
| [ADR-002](docs/ADR-002-stage-aware-failure-injection.md) | Failure-injection stage contract |

## 9. Roadmap status update template

Use this template when closing a work item:

- **Work item / phase:**
- **Status:** Not started / In progress / Complete / Blocked
- **Commit:** full SHA and link
- **CI:** exact run link, job results and test counts
- **Deployment:** exact commit and Vercel status; hosted flows actually exercised
- **Changes:** implementation and documentation updated
- **Evidence:** focused tests, integration tests and observed behavior
- **Limitations:** what remains unverified or out of scope
- **Next dependency:** the next item that can safely begin

---

**Operating rule:** the roadmap advances on verified behavior, not elapsed days, number of commits, screenshots or optimistic status labels.

- The Playwright lifecycle flow now verifies both deactivation and reactivation in the dashboard. Existing API security tests cover service-key protection for list, detail and status-update routes; existing UI/API tests cover masked identifiers and rejection of PAN/CVV/CVC fields.



#### Day 9 — Card expiry boundary and read-only lifecycle regression

**Objective:** close the remaining regression gap around derived expiry status without duplicating the Day 8 implementation or changing card lifecycle policy.

- Preserve the existing contract: an expiry date earlier than the current server-local date is exposed as `EXPIRED`; a card expiring today remains valid for that date.
- Verify that list and detail GET responses both expose the derived status without persisting it to PostgreSQL.
- Retain the existing controls: manual EXPIRED assignment is rejected, expired cards cannot be reactivated, and authorization independently checks card status and expiry.
- Retain service-key protection for card list/detail/status routes and masked synthetic card identifiers; do not add PAN/CVV/CVC fields.
- No hosted status mutation or card creation is part of this Day 9 code increment. Hosted write acceptance remains a separately controlled phase.

**Implementation:** API regressions were added in `tests/api/test_card_lifecycle.py` for (1) list reads deriving EXPIRED for a persisted INACTIVE expired card without mutating its stored status, and (2) a card expiring today remaining ACTIVE in both list and detail responses.

**Verification:** Day 9 regression tests are included in the 367 passing Python unit/API tests in exact-commit CI #443. Both Vercel checks also passed for commit `5033e338ebba7ae12ac3891773987ff2b4957611`.



## Hosted dashboard acceptance update (31 December 2026)

The user reports that all six hosted dashboard acceptance checks passed. These are recorded as **user-confirmed results**, not independently observed test evidence:

| ID | Acceptance check | Reported result | Evidence qualification |
|---|---|---|---|
| HOST-01 | Hosted merchant creation, editing and persistence | Passed | User-confirmed; no independent session artifact supplied. |
| HOST-02 | Hosted transaction workflows using controlled synthetic records | Passed | User-confirmed; no independent session artifact supplied. |
| HOST-03 | Responsive layout at mobile and tablet widths | Passed | User-confirmed; exact viewport/browser matrix not supplied. |
| HOST-04 | Keyboard navigation and accessibility | Passed | User-confirmed; no formal accessibility audit or assistive-technology evidence supplied. |
| HOST-05 | Browser console and network error inspection | Passed | User-confirmed; logs/trace not attached. |
| HOST-06 | Hosted API failure and recovery behaviour | Passed | User-confirmed; failure injection method and trace not attached. |

**Hosted acceptance summary: 6/6 user-reported checks passed.** This closes the corresponding user-confirmed acceptance items, while retaining the evidence qualification above. It does not certify all browser/device combinations or production readiness.

Exact-commit CI run [#426](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52904751494) completed successfully for documentation commit `6b75a3b9721fc26828175b738965df4d445323b7`: 367 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests passed; dashboard lint/build and Python/npm dependency audits passed. Both Vercel checks succeeded for that commit. The automated results are distinct from the six user-confirmed hosted checks.


## Day 10 payment-scheme catalogue verification (31 December 2026)

The existing catalogue foundation was audited rather than rebuilt. The current implementation already contains six seeded synthetic profiles (Visa, Mastercard and RuPay debit/credit), read-only list/detail endpoints, supported-value and cross-field validation, database integrity constraints, and a read-only dashboard with card-type/network filters and configuration details.

Day 10 regression hardening adds:
- A PostgreSQL privilege assertion that the runtime role can SELECT from `payment_schemes` but cannot INSERT, UPDATE or DELETE, and does not own the table.
- A Playwright catalogue workflow covering all six profiles, card-type and network filtering, and RuPay Credit configuration details.
- Continued API coverage for list/detail, status filters, unsupported query values, service-key protection, invalid configuration and database constraint enforcement.

**Automated status: complete and CI-verified.** Exact-commit CI [#443](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52909676344) passed for `5033e338ebba7ae12ac3891773987ff2b4957611`: 367 Python unit/API tests, 20 PostgreSQL integration tests and 17 Playwright E2E tests; dashboard lint/build and Python/npm dependency audits passed. Both Vercel status checks succeeded for the same commit. Hosted scheme listing/filter/detail acceptance remains a separate manual gate and must not be inferred from CI or deployment status. The six profiles remain synthetic product-level capability descriptions; they are not Visa/Mastercard/RuPay network rules, certifications, routing decisions or live integrations. No scheme write endpoint or merchant-to-scheme relationship is introduced.


## Day 10 exact-commit verification (31 December 2026)

The final Day 10 implementation commit is [`5033e338ebba7ae12ac3891773987ff2b4957611`](https://github.com/Atharvagarud137/PayGuard-AI/commit/5033e338ebba7ae12ac3891773987ff2b4957611). GitHub Actions [run #443](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52909676344) completed successfully on that exact commit. Results: 367 Python unit/API tests passed (1 warning), 20 PostgreSQL integration tests passed (1 warning), and 17 Playwright E2E tests passed (2 warnings). Dashboard lint and production build passed; Python and npm dependency audits passed. Both Vercel checks succeeded for the same commit.

The CI correction keeps ordinary application/API tests on the least-privilege `payguard_app` role and uses the separate migration-owner session only for deliberate database-constraint violation tests. The status-filter API test now verifies the seeded catalogue without inserting through the runtime role. No runtime write permission was restored to `payment_schemes`.

**Day 10 automated implementation and CI gate: complete.** Hosted scheme listing/filter/detail acceptance is still **not run** in this verification and remains a manual follow-up. The catalogue remains synthetic and read-only; this does not authorize live scheme routing or network integration.


## Day 10 hosted acceptance and regression closeout (31 December 2026)

The hosted Payment Scheme Catalogue at `https://pay-guard-ai-livid.vercel.app/` was exercised read-only. The browser session confirmed all six synthetic profiles, correct visible card sets for Debit/Credit and Visa/Mastercard/RuPay filters, the combined CREDIT + RUPAY result (RuPay Credit only), and the RuPay Credit configuration fields and Close action. No records were mutated. Tablet/mobile viewport testing and DevTools-level console/network inspection were not available.

The browser automation reported a conflicting result-counter observation: it continued to report `6 results` while the card grid changed. The source renders the counter from the filtered `visible.length`; the Playwright E2E regression now asserts the exact result count for all filter cases, including the singular `1 result`, and passed in CI #452. The discrepancy is therefore recorded as **unconfirmed and requiring direct reproduction**, not as a verified code defect. The dashboard environment labels were corrected from misleading `Local demo` / `API: localhost` to `Synthetic demo` / `API: same-origin proxy`.

Exact code HEAD [`cf70a6b5db99fa4bcc8ebdd2f638c75cc577bf39`](https://github.com/Atharvagarud137/PayGuard-AI/commit/cf70a6b5db99fa4bcc8ebdd2f638c75cc577bf39) passed CI [#452](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52916399028): 367 Python unit/API tests, 20 PostgreSQL integration tests and 17 Playwright E2E tests; dashboard lint/build and Python/npm dependency audits passed. Both Vercel checks passed for that exact commit. This closes the Day 10 automated and core hosted catalogue gates, with the counter discrepancy retained as a follow-up. Production/public payment use remains NO-GO.


## Day 11 — Scheme-domain decisions and integration-boundary audit (31 December 2026)

**Status: Complete (audit and documentation only).**

The Day 11 checkpoint validated the existing scheme-domain decisions against the current implementation instead of rebuilding already-completed catalogue work.

### Findings

- The catalogue remains a read-only registry with list/detail GET routes. No scheme write API exists.
- The six synthetic profiles are descriptive capability records. Their configuration.transaction_types values are validated metadata and are not consulted by the payment service during authorization, capture, settlement or refund.
- Cards store a network attribute independently; neither card nor transaction records reference payment_schemes through a scheme foreign key.
- No merchant-to-scheme relationship, scheme selection, eligibility engine, network routing or live Visa/Mastercard/RuPay integration exists.
- Runtime access to payment_schemes remains SELECT-only; catalogue changes belong to reviewed migration-owner operations.

### Decision

No implementation or migration change was warranted. Adding a scheme foreign key, merchant-scheme mapping, compatibility enforcement or routing without an approved product contract would turn descriptive catalogue data into invented payment policy. Future enforcement must first define profile selection, compatibility semantics, lifecycle behavior and API failure responses, then add focused regression coverage.

### Documents reconciled

- docs/PAYMENT_SCHEME_CATALOGUE_RULES.md
- docs/ARCHITECTURE.md
- docs/API_SPEC.md
- docs/API_UI_COVERAGE.md
- docs/TEST_STRATEGY.md

### Verification and limitations

The baseline immediately before this documentation increment was commit 66821f67898e8bdf3df9b5ce93964a7b9d304865. GitHub Actions run [#453](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52916941914) passed on that exact commit, including 367 Python unit/API tests, 20 PostgreSQL integration tests and 17 Playwright E2E tests, plus dashboard lint/build and Python/npm dependency audits. Both Vercel status checks succeeded for the same commit. The Day 11 documentation commit `cd129b15c298eea32844e1790f7b98d0622cdf2a` was subsequently verified by CI run [#459](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52920677493): all three required jobs passed and both Vercel checks succeeded for that exact SHA.

The Day 10 hosted result-counter discrepancy remains unconfirmed and is not closed by this audit. No new hosted mutations, network integrations or payment behavior were exercised.

**Exit:** domain boundary and current non-integration are explicit across the catalogue, architecture, API, UI coverage and test strategy documents. Exact-HEAD CI #459 and both Vercel checks passed for `cd129b15c298eea32844e1790f7b98d0622cdf2a`.


## Day 12 — Scheme integration requirements and transaction compatibility decisions (31 December 2026)

**Status: Complete (requirements and decisions only; no runtime integration).**

Day 12 builds on the Day 11 boundary audit. It converts the open questions into an explicit pre-implementation contract without inventing scheme behavior.

### Decisions

- The six synthetic profiles remain a read-only descriptive catalogue.
- No profile is inferred from a card network, merchant or transaction operation.
- Catalogue labels `PURCHASE`, `REFUND`, `REVERSAL` and `AUTHORIZATION_HOLD` are not aliases for authorization, capture, settlement or refund service methods.
- No scheme eligibility check, routing, merchant-scheme association, transaction scheme reference, API field or migration is approved.
- A future implementation must define selection source, card/merchant/geography compatibility, profile lifecycle, operation mapping, stable pre-mutation rejection semantics, atomicity/idempotency, evidence snapshot and replay behavior.
- A minimum positive/negative, lifecycle, concurrency and replay test matrix is recorded before implementation.

### Documents updated

- `docs/PAYMENT_SCHEME_INTEGRATION_REQUIREMENTS.md` (new requirements and decision record).
- `docs/PAYMENT_SCHEME_CATALOGUE_RULES.md`.
- `docs/ARCHITECTURE.md`.
- `docs/API_SPEC.md`.
- `docs/API_UI_COVERAGE.md`.
- `docs/TEST_STRATEGY.md`.
- `docs/PRD.md`.
- `docs/RELEASE_READINESS.md`.
- `ROADMAP.md`.

### Verification and limitations

This is a documentation-only increment. No payment behavior, API, UI, database schema, migration, role privilege or hosted record was changed. Existing Day 11 exact-HEAD CI evidence is not evidence for this new commit; the new exact-HEAD CI and deployment checks must pass before this documentation increment is marked verified. No new test count is claimed.

The Day 10 hosted result-counter discrepancy remains unconfirmed and is not addressed by this design checkpoint. Production/public payment use remains NO-GO.

**Exit:** the integration boundary and the minimum contract required before scheme-aware behavior are documented consistently. Day 13 may proceed only within its separate transaction-workflow scope and must not silently introduce scheme enforcement.


## Days 13–17 — Transaction lifecycle reliability hardening (31 December 2026)

Days 13–17 are consolidated into one engineering milestone with five internal checkpoints. The detailed decision record is [Transaction Lifecycle Hardening](docs/TRANSACTION_LIFECYCLE_HARDENING.md). The existing authorization, partial capture, settlement, refund, idempotency and row-lock implementations were audited before adding tests. This increment adds three PostgreSQL-backed interleaving regressions in `tests/api/test_transaction_atomicity.py`:

- Two independent partial captures of 400.00 against a 1,000.00 authorization both commit, with a cumulative captured amount of 800.00 and two capture events.
- Capture racing settlement ends in a valid CAPTURED or SETTLED state. Settlement cannot precede the capture it depends on; if it commits, settled amount equals captured amount.
- Settlement racing refund ends in SETTLED or PARTIALLY_REFUNDED. A refund cannot commit before settlement; if it commits, the refund total and lifecycle event agree.

Existing tests remain the coverage for amount boundaries, invalid transitions, partial/full refund limits, idempotency replay/conflict, duplicate concurrent requests and rollback after injected persistence failures. The new tests use independent PostgreSQL sessions and the existing bounded concurrency harness. No sleeps or assumptions about which worker wins are used.

**Monetary semantics decision remains open:** authorization currently deducts the authorized amount from `Card.balance`; capture does not release an uncaptured remainder; refund does not credit the card balance. The current code therefore treats the card balance as a synthetic authorization-available balance with no implemented release/refund ledger. Whether that is the intended product model is not established by the current requirements. Do not change balance behavior, add a ledger, or infer refund-credit semantics until an explicit product decision defines balance meaning, authorization expiry/reversal, partial-capture release, refund crediting and audit representation.

No runtime payment behavior, API contract, migration, scheme integration or hosted payment data was changed. No real PAN/CVV, customer, merchant or payment-network data is used.

**Exit gate:** exact-HEAD CI must pass the Python/API/PostgreSQL, dashboard E2E and dependency-audit jobs; both Vercel checks must succeed for the same SHA. Test counts and deployment status are recorded only after querying that exact commit. Public/production payment use remains NO-GO.

## Day 18 — Audit, webhook and observability baseline (2 January 2027)

**Status: Complete.** Baseline reviewed at `8ccdf8c21beb7100fb78fb7136481c959cf80bab`; the focused regression and correlation-logging changes were merged through [PR #3](https://github.com/Atharvagarud137/PayGuard-AI/pull/3). Final verification passed on `main` HEAD `2a5772f1f73f0f8df6267af51c2519e7c68b9fb3`: GitHub Actions run [#488](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/53172500525) passed all three required jobs, and both Vercel checks succeeded for that exact SHA. This closes the bounded inspection, regression and instrumentation increment.

### Objective

Establish end-to-end traceability for a synthetic payment operation across its persisted lifecycle event, audit record, webhook event and delivery attempts. Confirm which records are committed atomically, which are created later by the worker, and whether failures leave consistent evidence. Add only the smallest missing regression or correlation improvement demonstrated by the inspection.

### Work sequence

1. **Establish the exact baseline**
   - Confirm the current `main` HEAD and inspect the audit, webhook event/outbox, delivery, repository, service, route and worker implementations.
   - Read the relevant migrations and existing audit/webhook tests before changing code.
   - Record the exact baseline SHA and existing test coverage. Do not infer behavior from model names or old roadmap notes.

2. **Map the evidence path**
   - Trace one successful synthetic payment mutation from request through transaction/lifecycle event, audit insertion, webhook event/outbox insertion and delivery record.
   - Trace a rejected or rolled-back mutation and identify which records must not survive the rollback.
   - Document the transaction boundary: payment-state changes and their required durable evidence must commit or roll back together where the current contract requires it; asynchronous delivery attempts are a later worker concern.
   - Identify the stable identifiers available at each layer (request/correlation ID, transaction ID, lifecycle-event ID, audit sequence/event ID, webhook event ID and delivery ID). Do not add redundant identifiers where an existing one already provides the link.

3. **Verify audit invariants**
   - Confirm audit sequence continuity, previous-hash linkage and event-hash verification.
   - Confirm concurrent audit inserts remain serialized and a rolled-back business mutation does not leave a misleading success audit/outbox record.
   - Confirm redaction remains applied and no raw request body, credentials, PAN or CVV/CVC can enter logs or audit evidence.
   - Preserve the documented limitation: the hash chain is tamper-evident against ordinary application operations, not immutable against a database owner or superuser.

4. **Verify webhook evidence invariants**
   - Confirm a committed event has the expected durable delivery record(s), and a rolled-back mutation does not leave an orphaned event for an operation that never committed.
   - Confirm delivery state and attempt history remain inspectable after success and failure.
   - Check duplicate/replayed payment requests against the actual idempotency contract. Add a regression only if evidence shows duplicate outbox creation is possible or the intended one-event-per-committed-mutation invariant is not covered.
   - Keep delivery semantics **at-least-once**. Do not claim exactly-once delivery or assume consumers are idempotent without evidence.

5. **Add bounded observability**
   - Define and use structured correlation fields for the request/payment and webhook path where missing.
   - Logs should carry stable IDs and outcome/stage information, not secrets, raw payloads or sensitive card data.
   - Avoid introducing a metrics vendor, distributed tracing dependency or broad logging rewrite. A small, testable correlation improvement is the maximum scope for this day.

6. **Regression and documentation**
   - Add focused unit/API/PostgreSQL integration tests for any verified gap, including rollback and concurrent behavior where relevant.
   - Update the relevant audit/webhook documentation and `docs/TEST_STRATEGY.md` only where the implementation contract or coverage changes.
   - Run focused tests locally where practical, then require all existing CI jobs and both Vercel checks to pass on the exact final `main` SHA.
   - Record the actual commit, CI run, deployment checks, test counts and any unverified hosted behavior. Do not use deployment success as a substitute for hosted workflow acceptance.

### Preflight findings and implementation scope (1 January 2027)

The baseline review confirmed the following implementation-level evidence path:

| Stage | Persisted record / identifier | Link to the next stage |
|---|---|---|
| Payment mutation | `transactions.id` / API `transaction_id` | `transaction_events.transaction_id` |
| Lifecycle evidence | `transaction_events.id`, `transaction_id`, `event_type` | Same transaction ID is retained by audit and webhook aggregate records |
| Audit evidence | `audit_events.id`, `chain_sequence`, `transaction_id`, `correlation_id` | Transaction and request correlation IDs |
| Webhook event | `webhook_events.event_id`, `aggregate_id`, `correlation_id` | `aggregate_id` is the payment transaction ID |
| Delivery state | `webhook_deliveries.delivery_id`, `event_id`, `attempt_count`, `status`, `last_attempt_at`, `next_attempt_at`, `last_error` | `event_id` links to the immutable webhook event |

The route uses one request-scoped SQLAlchemy session for payment state, lifecycle events, audit insertion, webhook event/delivery insertion and idempotency response persistence. The route commits after these records are flushed; exceptions before commit roll back the shared transaction. The worker later claims and updates delivery state in separate transactions around HTTP I/O. This is at-least-once delivery: a receiver can accept an event while the acknowledgement is lost, so the same event can be sent again.

Verified baseline coverage includes audit sequence/hash verification, privileged tamper detection, append-only protection and redaction; webhook event/delivery persistence, outbox rollback on failure, delivery transitions, retry scheduling, dead-lettering, ordering and signature tests. The following gaps were selected for focused regression/instrumentation work:

- No dedicated API regression proved that a matching authorization idempotency replay leaves exactly one webhook event and one delivery.
- Existing outbox-failure coverage rolled back payment and outbox state, but did not inject a failure after audit insertion had flushed and assert that the audit row also rolled back.
- Request correlation IDs were persisted in audit and webhook records but were not consistently emitted in operational request logs. Worker logs reported only aggregate counts.
- A delivery row stores the latest attempt metadata and cumulative `attempt_count`, not an append-only row for every individual attempt. The current model is sufficient for current-state inspection; no separate attempt-history table is added without a concrete audit/retention requirement.

The merged implementation adds the two focused API regressions, request completion logs containing correlation ID, route, method and HTTP outcome, and per-delivery worker logs containing correlation ID, event ID, delivery ID, outcome and attempt count. Logs do not include request bodies, card data, credentials or webhook payloads. The merged changes are covered by the successful exact-HEAD CI run recorded below.

### Acceptance criteria

- [x] A documented evidence-flow map links the payment mutation, lifecycle event, audit record, webhook event and delivery state using real implementation fields.
- [x] Atomic commit/rollback expectations are explicit and covered by the replay and post-audit-flush rollback regressions.
- [x] Audit hash-chain, redaction and concurrent-insert protections remain passing in exact-HEAD CI.
- [x] Webhook event/delivery state, latest-attempt metadata and cumulative attempt count are inspectable; duplicate/replay behavior is covered. The schema does not retain an append-only row for every attempt, and that limitation is explicit rather than hidden.
- [x] Structured logs expose useful correlation IDs and outcomes without sensitive payloads or credentials.
- [x] No payment monetary semantics, scheme eligibility/routing, merchant policy, webhook delivery guarantee or database privilege boundary was changed.
- [x] Exact-HEAD Python/API/PostgreSQL tests, dashboard E2E, dependency audit and both Vercel checks pass for `2a5772f1f73f0f8df6267af51c2519e7c68b9fb3`.

### Day 18 verification closeout (1 January 2027)

- Merged implementation: [PR #3](https://github.com/Atharvagarud137/PayGuard-AI/pull/3).
- Final `main` HEAD: `2a5772f1f73f0f8df6267af51c2519e7c68b9fb3`.
- GitHub Actions [run #488](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/53172500525): Python Unit, API and Integration Tests; Dashboard End-to-End Tests; and Dependency Security Audit all completed successfully.
- Vercel frontend check: [successful deployment](https://vercel.com/atharva-40c2/pay-guard-ai/HYSuUkcY5ntmSNmGkacvd6bsCfCc).
- Vercel FastAPI check: [successful deployment](https://vercel.com/atharva-40c2/pay-guard-ai-3sx1/85xk5JUrhNcB8kEvY4yzsLrkwL76).
- The CI run's job metadata confirms the migration setup, Python/API tests, PostgreSQL integration tests, dashboard lint/build, Playwright E2E tests and dependency audits all completed successfully. Exact test counts are not recorded here because the job metadata did not expose them.
- The webhook delivery model remains at-least-once. The current delivery row records the latest attempt metadata and cumulative `attempt_count`; it is not an append-only per-attempt ledger. Adding that ledger is not required to close this day's agreed scope.

**Exit:** Day 18 is closed. No further Day 18 implementation is pending. Stale `in_progress` delivery recovery and dead-letter redrive remain explicitly deferred follow-up work, not unfinished Day 18 acceptance criteria.

### Explicit non-goals

- Implementing stale `in_progress` lease recovery or dead-letter redrive; these are candidates for Days 19–20 after this baseline is understood.
- Adding a new audit storage system, external WORM anchor, metrics backend or distributed tracing platform.
- Changing webhook retry/backoff limits or delivery ordering semantics without a separately reviewed contract.
- Changing card balance, authorization-hold, capture-release or refund-credit semantics.
- Adding live payment-network integration or using real payment/card data.

### Timebox and stop rule

Target one focused session of approximately 2–3 hours. If the inspection finds no material gap, close Day 18 with the evidence map and regression verification rather than manufacturing a feature. If a defect requires a schema migration, a broad refactor or a product/domain decision, document it and stop for review instead of expanding the day's scope.

## Vercel deployment recovery (1 January 2027)

**Historical checkpoint: superseded by the Day 18 verification closeout below.**

The Vercel projects had healthy Production deployments on older commits (`d8f357e` for the dashboard and `93909c4` for the FastAPI project), while GitHub's then-current `main` commit `42a37663e7d486c806b2bbc67a6f0cc3a1eccab1` retained two failed Vercel statuses reporting a 24-hour deployment rate limit. The old Ready deployments were not evidence that the latest commit had deployed.

A follow-up commit initially made the proxy's Node environment access explicit through `node:process`. Vercel's subsequent build diagnostics still reported missing Node global types, so this was replaced with a minimal local TypeScript declaration for the runtime `process.env` shape in `dashboard/proxy.ts`. This keeps the Vercel proxy's server-only environment access typed without depending on ambient Node global declarations. The effective source change is in commit `88714db1fc72f3e3816cb9d8f8c4d88c7ba1030a`.

**Verification at this checkpoint:**
- GitHub Actions run [#479](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/53137548931) was still running. Dependency Security Audit had passed; Python/API/integration and Dashboard E2E jobs were in progress.
- The Vercel frontend check for the same commit had completed successfully.
- The Vercel FastAPI check was still pending.
- Therefore the exact-HEAD combined status was pending, not green. No claim is made that the backend deployment or full CI gate has passed.

**Next gate:** verify both Vercel checks and all three required CI jobs against the final `main` HEAD after this roadmap addendum. If the proxy type error persists, inspect the exact Vercel build output before making another code change. Do not overwrite commit statuses manually or treat a deployment on an older SHA as current.

**Follow-up after Day 18 closeout:** the roadmap-only commit `06a561be16b010f869e757f7bbcbaa717ff83efc` records the completed Day 18 evidence and checklist. It changes documentation only; it does not alter application code. At the time of this update, both Vercel checks for this documentation commit were still pending. The successful Day 18 application-code verification remains the exact implementation commit `2a5772f1f73f0f8df6267af51c2519e7c68b9fb3`, with CI #488 and both Vercel checks passing. Do not describe the newer documentation commit's deployment checks as passed until their statuses finish.

## Dashboard traffic analytics (1 January 2027)

**Status: Merged and deployment checks passed.** [PR #4](https://github.com/Atharvagarud137/PayGuard-AI/pull/4) was merged as `bf6018fc6402507fb07f86333ad3e1cc8a96e95c`. GitHub Actions [run #493](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/53180532904) passed all three required jobs, and both Vercel checks succeeded for that exact commit. The Vercel Production deployment is Ready; the user-provided Vercel screenshot also shows Enable Web Analytics marked complete. Traffic collection still requires real visits and visible analytics data; no historical traffic is backfilled.

The dashboard uses React 19 and Vite 8, not Next.js. The proposed integration adds `@vercel/analytics` to `dashboard/package.json` and its npm lockfile, then initializes the Vercel analytics client once from `dashboard/src/main.tsx`. No backend, database, payment flow, API key or server-side secret is changed.

After the PR is merged, enable Web Analytics in the Vercel dashboard for the frontend project and redeploy/promote the resulting production deployment. Data collection starts only after the integration is deployed and visitors load the site; no historical traffic is backfilled. The Vercel Hobby allowance currently includes 50,000 analytics events per month and a one-month reporting window.

**Scope limitation:** the dashboard uses local React state to switch between sections rather than URL routes. The generic React `inject()` integration does not provide route-level reporting for those internal sections. This increment is intended to measure overall site visits and page views, referrers and available visitor/device/browser/location breakdowns, not per-section feature usage. Custom events are not included in the Hobby plan.

**Verification closeout:** exact-commit CI #493 passed Python/API/PostgreSQL, dashboard E2E and dependency audit; both Vercel checks passed for `bf6018fc6402507fb07f86333ad3e1cc8a96e95c`. The user screenshot confirms a Ready production deployment on `main` at this commit and the Vercel recommendation **Enable Web Analytics** is checked. Confirm actual visitor/page-view data separately after production visits.
