# ADR-002: Stage-aware failure injection

- **Date:** 30 November 2026
- **Status:** Accepted for incremental implementation
- **Scope:** Day 11 design only. No runtime code, API contract, tests or database changes are added by this ADR.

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

## Day 12 implementation acceptance criteria

1. Authorization-only allowlisted stage mapping, disabled in production.
2. Pre-mutation fault proves no mutation.
3. Pre-commit fault proves complete request transaction rollback.
4. Post-commit fault returns 504 only after commit, with durable payment/audit/idempotency evidence.
5. Same-key/same-request retry returns the stored response and proves exactly one tested mutation.
6. Missing key, unsupported operation/stage and unknown stage values are rejected.
7. Same-key/different-request behavior remains HTTP 409.
8. Unit/API tests run against isolated PostgreSQL and the CI gate passes.

This acceptance list is specific to the tested scenario and is not a universal exactly-once guarantee.
