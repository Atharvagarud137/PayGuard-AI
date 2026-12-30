# PayGuard-AI scenario domain model

## Current scenario implementation status (30 December 2026)

This note supersedes older pending-status statements below where they conflict with later implementation evidence. Scenario definitions and runs are persisted; the runner uses caller-injected handlers; assertion evaluation, persisted evidence, ordered timelines, reports and replay metadata are implemented within the documented boundaries. The scenario runner does not execute arbitrary user code and does not expose an unrestricted scenario execution endpoint.

Authorization failure simulation includes `PRE_MUTATION`, `PRE_COMMIT` and `POST_COMMIT_RESPONSE_LOSS` stages in the controlled development/test contract. The post-commit 504 is a synthetic ambiguity surrogate, not a literal socket disconnect or crash. See [ADR-002](ADR-002-stage-aware-failure-injection.md) for the accepted stage contract.

Current-head scenario and reliability evidence was rechecked in CI run [#292](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/51962263791). The later card-detail implementation passed CI run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928); the subsequent documentation commit passed run [#383](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686301083). Historical pending notes below describe their original checkpoints only.


**Status date: 15 December 2026.** Day 3's typed schema layer, Day 5's versioned definition/run storage, Day 6's deterministic runner and Day 7's assertion registry/finalization are implemented. GitHub Actions run [#93](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45749516234) passed all three jobs. Exact test counts were not available in the inspected CI API response. The Day 3 isolated schema run is historical evidence, not full-repository verification.

## Boundary

Scenario definitions are declarative data, not executable code. They contain a typed action enum, scalar parameters, ordered dependencies and typed assertions. The schema rejects undeclared model fields, nested parameter values and parameter names commonly used for executable payloads (`script`, `command`, `cmd`, `executable`, `expression`, `eval`, `shell`). These restrictions are a schema boundary, not a substitute for future runner-side validation or security review.

The schema module itself does not execute actions or invoke payment APIs. Scenario persistence and basic execution are provided by separate storage and runner modules; failure injection and report generation are implemented as separate authorization/API and report modules.

## Definition schemas

- **ScenarioDefinition:** scenario ID, name, positive version, description, tags, creation timestamp, ordered steps and assertions.
- **ScenarioStepDefinition:** stable step ID, one of the declared actions, inert scalar parameters and dependencies on earlier steps.
- **ScenarioAssertionDefinition:** stable assertion ID, one of the declared assertion kinds, typed expected value and optional target step.

Actions currently represented in the schema are `authorize`, `capture`, `settle`, `refund`, `response_loss_after_commit`, `retry` and `verify`. Assertion kinds are `step_status`, `transaction_status`, `idempotency_replay`, `transaction_count`, `amount_invariant` and `audit_integrity`. These enum values are accepted action identifiers. The Day 6 runner dispatches only to handlers explicitly injected by its caller; the enum does not grant default implementations or permit arbitrary code. Payment mutation and response-loss steps validate their required/allowed parameter fields, non-empty identifiers and positive finite Decimal amounts with at most two fractional places.

## Run/result schemas

- **ScenarioRun:** UUID, scenario ID/version, status, creation/start/finish timestamps and optional failure reason.
- **ScenarioStepResult:** step ID, status, timing, scalar output and optional error.
- **ScenarioAssertionResult:** assertion ID, status, expected/observed values and optional message.
- **ScenarioRunResult:** scenario-version snapshot, run metadata, step results and assertion results.

The schemas validate lifecycle timestamp combinations, timezone-aware timestamps, identifier uniqueness/references, result IDs, expected-value consistency, and the completeness of a successful run. A failed run must include a failed step/assertion or a failure reason.

## Validation rules

- IDs use a restricted lowercase identifier format and are unique within a scenario/result set.
- Step dependencies must refer to earlier steps, preserving explicit ordering and preventing forward references/cycles in this representation.
- Assertion targets must refer to declared steps.
- Definitions and results reject undeclared fields.
- Parameter/output values are limited to scalar strings, integers, booleans or finite decimals; nested data and executable-oriented parameter keys are rejected.
- Monetary assertion values are non-negative finite decimals with at most two fractional places.
- Passed runs require every defined step and assertion to have a passing result.

## Day 6 runner skeleton\n\n`ScenarioRunner` receives an explicit action-to-handler mapping and an optional clock. It runs steps in their declared order, passes a copy of accumulated outputs to each handler, captures validated scalar outputs, sanitizes exceptions, marks dependent steps skipped after failures, and continues independent steps. A missing handler is a step failure. Results are returned in a `ScenarioRunResult` object and are not persisted by the runner.\n\nThe runner deliberately left run status `RUNNING` and assertion results empty through Day 6. Day 7 now evaluates assertions and finalizes runs. Run results and assertion observations remain in-memory only.\n\n## Remaining roadmap work\n\n

## Day 7 assertion evaluation and finalization (26 November 2026)

`AssertionRegistry` evaluates the six schema-defined assertion kinds deterministically:

- `step_status`: compares the target step's result status.
- `transaction_status`: reads the target step's `transaction_status` output (string values are normalized to the payment status enum).
- `idempotency_replay`: reads the `idempotency_replay` boolean output.
- `transaction_count`: reads the `transaction_count` integer output.
- `amount_invariant`: reads the `amount_invariant` Decimal output.
- `audit_integrity`: reads the `audit_integrity` boolean output.

For non-status assertions, an explicit target step restricts the observation source. Without a target, the latest step in declared scenario order containing the observation key is used. Missing or type-invalid observations fail rather than silently pass. Messages are generic and do not include arbitrary handler values.

Assertions are evaluated after step execution. The run is finalized as `PASSED` only when all defined steps and assertions pass; otherwise it is `FAILED` with a generic failure reason. Assertion results and step outputs are not persisted yet. CI run [#93](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/45749516234) passed all three jobs.

**Limits:** observations come from caller-injected handlers, not live payment/database/audit queries. No default action handlers, persisted evidence, report export or replay are added here. No local suite was executed because this environment lacks an executable checkout/terminal.

## Day 10 replay metadata and deterministic replay (29 November 2026; CI verified run #105)

- A replay request creates a pending run from a previously terminal run with persisted evidence. The new run references its source through `replay_of_run_id` and retains the exact frozen scenario snapshot and digest.
- `POST /api/v1/scenario-runs/{run_id}/replays` creates replay metadata; it does not execute handlers.
- The caller-injected `replay_scenario` helper executes a pending replay record using handlers supplied by the caller. The runner preserves replay lineage and the replay record's creation timestamp.
- Reproducibility tests compare the scenario digest, status, step outputs/errors, assertion observations and ordered event payloads using fixed deterministic handlers and a fixed clock. Run IDs and timestamps are excluded from the observable-result comparison.
- No seed is persisted because the current handler boundary has no seeded-randomness contract. This test does not claim reproducibility for nondeterministic handlers or real payment operations.
- CI run #105 passed all three jobs: 196 Python/unit/API tests (1 warning), 6 E2E tests (2 warnings), and dependency audits. Local tests were not executed.


## Day 11–13 failure-injection and retry scenario

Day 11 accepted the stage-aware contract in [ADR-002](ADR-002-stage-aware-failure-injection.md). Day 12 implements the authorization-only `POST_COMMIT_RESPONSE_LOSS` stage: the payment mutation, lifecycle/audit records and idempotency response commit before the synthetic HTTP 504. CI run [#110](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46568819494) passed all three jobs.

Day 13 adds an API-backed declarative scenario test with three ordered actions: `RESPONSE_LOSS_AFTER_COMMIT`, `RETRY` using the same key and request without the fault header, and `VERIFY` against persisted state. Assertions verify response replay, a single transaction, authorized status and the expected post-authorization balance. The test also submits the completed result through the scenario evidence API and checks its stored timeline. The API handlers are injected only by the test; the runner still has no default payment handlers and does not expose an executable scenario endpoint. CI verification is pending.

The synthetic 504 is an ambiguity surrogate, not a literal TCP disconnect, process crash or infrastructure outage. `PRE_MUTATION`, `PRE_COMMIT` and `POST_COMMIT_RESPONSE_LOSS` are implemented within the documented authorization failure-simulation contract. No universal exactly-once claim is made.


## Current verification note (14 December 2026)

The scenario schema, persistence, runner, assertion, evidence, report and replay increments described above remain implemented with their stated boundaries. The Day 23 concurrency harness is a separate test utility in `tests/concurrency.py`; it does not change scenario schema or runtime execution semantics. The latest completed full CI baseline is [run #146](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49212063005), including 264 Python unit/API tests, 6 dashboard E2E tests and dependency audits. The latest documentation-only updates are tracked by [run #155](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49213985434), pending at the time of this review. Earlier run references in this document are historical evidence for the specific increment they describe.


## Current-head scenario verification addendum (27 December 2026)

The scenario model, runner, assertion registry, persistence repository, evidence API and their unit/API integration tests were rechecked against current `main` HEAD `2eb24393e2023b975edbc4b68e494361f72295e2`. CI [run #292](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/51962263791) passed all three required jobs. No missing Day 3–8 runtime component or acceptance-test category was identified. The runner continues to use caller-injected handlers; it does not execute arbitrary scenario code or claim to perform real payment operations. Local test execution is not claimed.
