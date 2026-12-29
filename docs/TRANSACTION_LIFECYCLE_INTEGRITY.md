# Transaction Lifecycle Integrity

## Scope

Migration `013_transaction_lifecycle_integrity` adds database-level checks to prevent unsupported transaction statuses and lifecycle/amount combinations. The constraints complement service-layer validation; they do not replace it.

## Supported state invariants

- `AUTHORIZED` and `DECLINED`: no captured, settled, or refunded amount.
- `CAPTURED`: captured amount is positive; settlement and refund amounts are zero.
- `SETTLED`: settled amount is positive; refunded amount is zero.
- `PARTIALLY_REFUNDED`: settled and refunded amounts are positive, and refunded amount is less than settled amount.
- `REFUNDED`: settled amount is positive and refunded amount equals settled amount.
- Existing amount ordering checks continue to enforce capture <= authorization, settlement <= capture, and refund <= settlement.

Partial captures and partial refunds remain supported. A settled transaction need not have captured its entire authorization.

## Migration

Apply using the trusted migration-owner connection from a controlled environment:

```powershell
alembic upgrade head
alembic current
```

Expected revision: `013_transaction_lifecycle_integrity (head)`. Remove the temporary migration-owner environment variable after use. Never expose database credentials in source control or chat.

## Verification

`tests/api/test_transaction_integrity.py` checks valid and invalid lifecycle states against PostgreSQL constraints. Existing authorization, capture, settlement, refund, idempotency, and concurrency suites remain part of regression coverage.
