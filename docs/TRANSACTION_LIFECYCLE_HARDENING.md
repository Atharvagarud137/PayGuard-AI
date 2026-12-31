# Transaction lifecycle hardening: Days 13–17

**Status:** Regression additions implemented; exact-HEAD CI and deployment verification are the exit gate.

## Scope

This milestone audits and hardens the existing synthetic authorization, capture, settlement and refund lifecycle. It does not add new payment behavior or scheme integration.

## Existing service behavior

- Authorization validates card state and balance while holding the card row lock, deducts the authorized amount from the synthetic card balance and creates an AUTHORIZED or DECLINED transaction.
- Capture supports cumulative partial captures while the transaction is AUTHORIZED or CAPTURED. Captured total cannot exceed authorized amount.
- Settlement is allowed only from CAPTURED and sets settled amount to captured amount.
- Refund is allowed only from SETTLED or PARTIALLY_REFUNDED and cannot exceed the remaining settled amount.
- Capture, settlement and refund serialize read-modify-write operations using a transaction-row lock.
- Supported idempotent requests coordinate through a transaction-scoped PostgreSQL advisory lock. The payment mutation and stored replay response share the request transaction.

## Regression additions

The following tests use independent PostgreSQL sessions and the existing bounded concurrency harness:

1. Two 400.00 captures against a 1,000.00 authorization both commit; captured total is 800.00 and exactly two CAPTURED lifecycle events are persisted.
2. Capture racing settlement ends in CAPTURED or SETTLED. A settled transaction must have settled amount equal to captured amount, and settlement cannot appear before capture.
3. Settlement racing refund ends in SETTLED or PARTIALLY_REFUNDED. A refund can commit only after settlement and the refunded total/event must match the final status.

The tests assert invariants, not a predetermined thread winner. They do not prove all possible schedules or guarantee behavior across arbitrary network and infrastructure failures.

## Monetary semantics: unresolved decision

Current behavior deducts the authorized amount from `Card.balance` during authorization. It does not release an uncaptured authorization remainder after partial capture, and it does not restore card balance after refund. The current schema does not model a separate ledger, posted balance, available balance or authorization-hold entity.

The code alone does not establish whether this is the intended product model. Therefore this milestone deliberately makes no accounting behavior change. Before implementing one, product/domain requirements must define:

- Whether `Card.balance` means available balance, posted balance or a simplified synthetic authorization budget.
- Whether authorization creates a hold or immediately consumes balance.
- When and how unused authorization is released, including partial capture, expiry, reversal and cancellation.
- Whether refunds credit the card balance and how partial/multiple refunds are represented.
- The corresponding transaction, event, audit, idempotency, concurrency and migration/reconciliation invariants.

No behavior should be inferred from the field name alone.

## Non-goals and safety boundaries

- No payment-network connectivity, scheme-based routing or merchant/scheme eligibility.
- No real cardholder, PAN, CVV/CVC, credential or production payment data.
- No hosted payment/card mutation.
- No new migration or API contract.
- No claim of production readiness, PCI compliance or universal exactly-once behavior.

## Exit criteria

- All required GitHub Actions jobs pass on the exact final commit.
- Both Vercel status checks succeed for that same commit.
- Test counts are recorded only from detailed logs for that exact run.
- Any unresolved balance-model decision remains visible and is not misrepresented as implemented.
