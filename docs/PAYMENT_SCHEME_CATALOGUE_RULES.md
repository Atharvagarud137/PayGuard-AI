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
