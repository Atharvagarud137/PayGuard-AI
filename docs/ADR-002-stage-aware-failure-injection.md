# ADR-002: Stage-aware failure injection

- **Date:** 30 November 2026
- **Status:** Implemented for the authorization path; all three stages are now CI-verified
- **Scope:** Day 11 design and subsequent authorization-only implementation. The original Day 12 slice implemented post-commit response loss; the repository audit later completed the pre-mutation and pre-commit stages.

## Context

The existing `X-Simulate-Failure` checks in `app/main.py` run at route entry and therefore represent pre-processing failures only. They do not distinguish a failure before a payment mutation, a rollback before commit, or an ambiguous client outcome after the mutation has committed. The reliability lab needs an explicit boundary that can be tested without arbitrary delay, random behavior, external services or real payment data.

## Decision

Introduce a small allowlisted stage-aware failure contract in the next implementation increment. Keep it inside the existing modular monolith and request transaction boundary. No plugin, script, command, dynamic handler or scenario-provided executable payload is allowed.

### Initial stage contract

| Stage | Injection boundary | Required behavior | Initial target |
|---|---|---|---|
| `PRE_MUTATION` | After request validation and idempotency-key validation/claim, but before the payment-domain mutation | Return a deterministic synthetic failure; no payment mutation is committed | Authorization |
| `PRE_COMMIT` | After the payment mutation and associated audit/idempotency writes have been staged, before the transaction commit | Abort and roll back the entire request transaction; no payment, audit or idempotency mutation from that transaction persists | Authorization |
| `POST_COMMIT_RESPONSE_LOSS` | Immediately after successful commit, before the normal response is returned | Return a synthetic HTTP 504 to represent an ambiguous client outcome. The payment, audit and idempotency response are already committed and must not be rolled back or altered | Authorization |

The first implementation target is authorization only. The stage enum and mapping must not imply support for capture, settlement, refund or card issuance until those routes have their transaction boundaries and tests explicitly reviewed.

### Contract and validation

- Use explicit, fixed injection values mapped to the supported stage. Do not accept arbitrary strings that are interpreted as executable instructions or arbitrary stage callbacks.
- Reject unknown values and stage/operation combinations that are not supported. Do not silently ignore a requested fault.
- Injection is disabled outside development and isolated test environments. Production behavior must fail closed.
- The post-commit ambiguous-outcome injection requires a non-empty `Idempotency-Key`. Without one, reject the request rather than deliberately induce an unsafe retry condition.
- A post-commit injection must happen only after the commit succeeds. If commit fails, the normal failure/rollback path applies and no post-commit response-loss injection is reported.
- The retry that proves recovery must use the same idempotency key and same request fingerprint, and must not carry the injection header. It must return the stored response without creating a second payment mutation.
- A same-key/different-payload retry remains a conflict and must not mutate payment state.
- Only synthetic cards, merchants and transaction identifiers are used.

### Transaction and evidence invariants

For `PRE_COMMIT`, the payment mutation, transaction lifecycle event, audit event and idempotency record are part of the same request transaction and must all roll back. No separate committed failure audit is required by this design; the deterministic injected fault itself is test evidence.

For `POST_COMMIT_RESPONSE_LOSS`, the successful payment mutation, its lifecycle/audit records and the stored idempotency response are committed atomically before the 504 surrogate. The retry must retrieve the original stored response. A second mutation, duplicate transaction or new response record would violate the scenario invariant.

### What this does and does not simulate

The 504 is a deterministic response-loss **surrogate**: the test client receives an error response after the mutation commits. It is not a literal network packet drop, client socket disconnect, process crash, database commit ambiguity or gateway infrastructure outage. Those require separate integration techniques and are not claimed by this stage contract.

The existing generic simulation values are pre-processing-only until the implementation replaces or maps them explicitly. This ADR does not change their current behavior.

## Implementation sequencing and Day 12 slice acceptance

Day 12 is intentionally limited to the `POST_COMMIT_RESPONSE_LOSS` authorization stage. The `PRE_MUTATION` and `PRE_COMMIT` boundaries remain planned for later ambiguous-outcome work; they are not represented as implemented.

Day 12 acceptance criteria:

1. The post-commit stage is an explicit allowlisted value, supported for authorization only, and disabled outside development/test.
2. A non-empty idempotency key is mandatory.
3. The authorization mutation, lifecycle event, audit event and stored idempotency response commit before the synthetic 504 is returned.
4. A same-key/same-request retry without the fault header returns the stored response without a second transaction, balance mutation or audit event.
5. Unsupported operation and unknown failure values are rejected.
6. Existing same-key/different-request behavior remains HTTP 409.
7. Tests use isolated PostgreSQL and synthetic identifiers/data; the CI gate must pass.

The remaining `PRE_MUTATION` and `PRE_COMMIT` stages require separate implementation and rollback evidence. No universal exactly-once or real-network-loss claim is implied.

This acceptance list is specific to the tested scenario and is not a universal exactly-once guarantee.


## Day 12 implementation status (1 December 2026; CI verified)

The authorization-only `POST_COMMIT_RESPONSE_LOSS` value is implemented in `app/failure_simulation.py` and wired to the authorization route. It requires an idempotency key, commits the mutation/audit/lifecycle/idempotency data, and then raises the synthetic HTTP 504. A retry without the fault header returns the stored response. The API test checks the committed state and the single-mutation invariant. Commit [`0c7d45f`](https://github.com/Atharvagarud137/PayGuard-AI/commit/0c7d45f7a5f111113001b5905b712a2d244fc860) was verified by [CI run #110](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/46568819494), with all three jobs passing. No local tests were run in the scheduled environment.

## Day 13 scenario-level retry validation (2 December 2026; CI pending)

A new API integration test composes the authorization response-loss path with the declarative scenario runner. Test-only handlers call the real synthetic API: the first step receives the post-commit 504, the second retries the identical request with the same idempotency key and no fault header, and the third inspects persisted state. The scenario asserts response replay, one transaction, authorized status and a single balance debit. The test also verifies one audit event, one idempotency record and persisted evidence/timeline. This is test-only handler wiring, not a default runtime action registry or production scenario execution endpoint. CI verification is pending.


## Follow-up implementation: complete authorization stage contract (15 December 2026)

The repository audit completed the two stages originally deferred after Day 12:

- `PRE_MUTATION` is raised after request validation and the transaction-scoped idempotency claim, but before payment mutation. The request rollback releases the lock and leaves payment, audit, outbox and idempotency tables unchanged.
- `PRE_COMMIT` is raised after the payment mutation, lifecycle/audit/outbox writes and idempotency response have been staged, but before commit. The route's normal HTTP-exception rollback removes all staged writes.
- `POST_COMMIT_RESPONSE_LOSS` remains after the successful commit and still requires a non-empty idempotency key.
- All three stages are authorization-only, allowlisted, rejected for other operations and disabled outside development/test.

PostgreSQL API tests assert unchanged card balance and no committed transaction, idempotency record, audit event or webhook event for both rollback stages. GitHub Actions [run #164](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49458469378) verified all three stages and the rollback invariants; the Python/API suite passed 275 tests.
