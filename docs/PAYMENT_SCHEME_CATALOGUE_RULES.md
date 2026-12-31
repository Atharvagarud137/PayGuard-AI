# Payment Scheme Catalogue Rules

## Scope

The catalogue contains synthetic card scheme profiles for deterministic payment-reliability testing. It does not provide live Visa, Mastercard or RuPay connectivity, network certification, or real payment processing.

The application exposes read-only scheme endpoints. Scheme records are seeded and maintained through reviewed database migrations; there are no public create, update, or delete endpoints.

## Supported values

| Field | Allowed values / rule |
|---|---|
| network_code | `VISA`, `MASTERCARD`, `RUPAY` |
| card_type | `DEBIT`, `CREDIT` |
| funding_model | Debit uses `BANK_ACCOUNT`; credit uses `CREDIT_LINE` |
| market_scope | `GLOBAL`, `REGIONAL`, `DOMESTIC` |
| primary_region | `GLOBAL` for global profiles; a region code for regional/domestic profiles |
| status | `ACTIVE`, `INACTIVE` |

The database enforces supported network codes, card type, market scope, funding model, status, funding/card-type consistency, nonblank identifiers, region/scope consistency, domestic/international support consistency, configuration JSON shape, and uniqueness of network/card-type/primary-region combinations. API response validation additionally checks transaction-type values and duplicates, and rejects unknown configuration fields.

## Configuration JSON

The `configuration` value must be an object containing:

- `transaction_types`: a non-empty list of unique values from `PURCHASE`, `REFUND`, `REVERSAL`, and `AUTHORIZATION_HOLD`.
- `notes`: nonblank text of at most 500 characters.

Unknown configuration keys are rejected by the API response schema. These values describe simulated capabilities only.

## Read API

- `GET /api/v1/schemes`: lists active profiles by default.
- `GET /api/v1/schemes?status=INACTIVE`: lists inactive profiles.
- `GET /api/v1/schemes?status=ALL`: lists all profiles.
- Optional `card_type` and `network` filters accept only supported values.
- `GET /api/v1/schemes/{scheme_id}`: retrieves one profile or returns 404.

Invalid filter values return 422. Scheme endpoints require the service API key outside the test environment.

## Database integrity migration

Alembic revision `012_payment_scheme_integrity` adds database constraints for supported networks, nonblank text, market/region consistency, domestic support rules, and the JSONB configuration shape. It also adds a composite index for status/network/card-type filtering. The migration does not change or reseed the six existing profiles. Transaction-type enum membership and duplicate detection remain API-schema responsibilities because they are validated on read and are not expressed as simple PostgreSQL CHECK constraints.

Apply this migration once through the trusted migration-owner workflow described in `docs/VERCEL_BACKEND_DEPLOYMENT.md`. Do not run migrations on Vercel cold starts and do not grant schema-write privileges to the runtime role.

## Database permissions

The runtime role `payguard_app` is granted SELECT on `payment_schemes` and is not granted INSERT, UPDATE, or DELETE. Schema and catalogue changes must be delivered through reviewed migrations using a separate migration-owner connection.

## Validation and release evidence

Automated tests cover seeded profiles, card-type/network/status filtering, detail retrieval, missing IDs, invalid query values, configuration validation, funding-model and market consistency, database rejection of invalid records and duplicate profiles, and service-key protection for list and detail endpoints. CI also runs the broader Python, dashboard, and dependency-security checks.


## Regression coverage

The API suite covers seeded profiles, list/detail behavior, status/card-type/network filters, unsupported query values, service-key protection, response-schema validation, database constraint rejection and duplicate profile rejection. PostgreSQL privilege tests additionally assert that the runtime role can read the catalogue but cannot insert, update or delete catalogue rows and does not own the table. Playwright covers the six-profile dashboard listing, card-type/network filtering and read-only configuration detail. These automated checks do not establish hosted acceptance or live network compatibility.


## Day 11 domain-boundary audit (31 December 2026)

The Day 11 audit compared this catalogue contract with the SQLAlchemy models, scheme routes, transaction/card persistence and service-layer payment lifecycle.

### Confirmed implementation boundary

- The catalogue is a read-only descriptive registry. The only scheme routes are list and detail GET operations; there are no scheme create/update/delete routes.
- PaymentSchemeDB has no relationship to cards, transactions or merchants. The transaction model has no scheme_id field, and the card model stores its network as a card attribute rather than a foreign key to a catalogue row.
- Payment execution does not consult configuration.transaction_types when authorizing, capturing, settling or refunding. Those values are validated catalogue metadata, not runtime enforcement or routing rules.
- No merchant-to-scheme association, scheme selection algorithm, network routing, issuer/acquirer behavior or live network adapter is implemented.
- The runtime database role remains read-only for payment_schemes; catalogue changes require reviewed migrations under the migration-owner workflow.

### Contract interpretation

A profile's network, card type, funding model, market scope, regional flags and transaction-type list describe a synthetic test profile for inspection and future product discussion. They do not establish that a card, merchant or transaction is eligible for a particular real-world network operation. In particular, a listed transaction type must not be interpreted as proof that the corresponding transaction workflow is currently integrated with or governed by that scheme profile.

Do not add a scheme foreign key, merchant-scheme relation, runtime compatibility check, routing behavior or migration until an explicit product requirement defines the selection source, compatibility semantics, lifecycle behavior and required failure responses. Any future enforcement must have an approved domain contract and focused tests before implementation.

**Day 11 outcome:** existing implementation is consistent with a read-only descriptive catalogue. No runtime code change or database migration is justified by this audit.


## Day 12 integration requirements and compatibility decision (31 December 2026)

The catalogue remains descriptive and read-only. No runtime compatibility enforcement is approved. A profile is not selected from a card's network, merchant identity or transaction operation, and no mapping is assumed between catalogue labels (`PURCHASE`, `REFUND`, `REVERSAL`, `AUTHORIZATION_HOLD`) and the payment service's authorization, capture, settlement or refund methods. In particular, capture and settlement are not silently represented by `PURCHASE`, and reversal is not treated as a synonym for refund.

Before any future enforcement, the product contract must define profile selection, card network/type compatibility, merchant eligibility, geography, profile lifecycle behavior, operation mapping, stable rejection semantics, atomicity/idempotency, evidence snapshots and replay behavior. The full decision checklist and minimum test matrix are in [Payment Scheme Integration Requirements](PAYMENT_SCHEME_INTEGRATION_REQUIREMENTS.md).

**Day 12 outcome:** no runtime code, API route, database relationship, privilege change or migration was justified. The six profiles remain synthetic catalogue metadata, not network rules or payment authorization controls.
