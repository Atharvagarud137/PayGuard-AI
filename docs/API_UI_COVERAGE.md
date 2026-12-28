# API-to-UI Coverage Matrix

Last reviewed: 28 December 2026 (main at the time of review)

This matrix distinguishes API availability, dashboard behavior, and automated evidence. A backend endpoint existing does not mean the dashboard uses it.

## Dashboard

| Capability | API | Dashboard | Evidence / status |
|---|---|---|---|
| Summary metrics | `GET /api/v1/dashboard/summary` | Overview cards | CI; frontend response fields aligned to API in `486bbbfa`. |
| Scenario runs | Scenario run endpoints | Scenario Runs page | Existing scenario E2E coverage. |

## Merchant management

| Capability | API | Dashboard | Evidence / status |
|---|---|---|---|
| List merchants | `GET /api/v1/merchants` | Merchants page | API and E2E smoke coverage. |
| Search by name or ID | `GET /api/v1/merchants?q=...` | Client-side search over loaded list | API integration tests and dashboard control. Dashboard does not currently send the query parameter. |
| Filter by status | `GET /api/v1/merchants?status=...` | Client-side status filter | API integration tests and dashboard control. Dashboard does not currently send the status parameter. |
| Retrieve one merchant | `GET /api/v1/merchants/{merchant_id}` | Detail panel populated from list data | API integration test; detail panel exists. Dedicated detail fetch is not wired into the panel. |
| Create merchant | `POST /api/v1/merchants` | Create form | Integration and user-confirmed hosted smoke test. |
| Update name/status | `PATCH /api/v1/merchants/{merchant_id}` | Edit form | Integration and user-confirmed hosted smoke test; Vercel proxy forwards PATCH. |

## Card management

| Capability | API | Dashboard | Evidence / status |
|---|---|---|---|
| List cards | `GET /api/v1/cards` | Cards page | API and Playwright E2E coverage. |
| Issue synthetic card | `POST /api/v1/cards` | Issue Card form | API and Playwright E2E coverage. |
| Retrieve one card | `GET /api/v1/cards/{card_id}` | Card details panel | API lifecycle tests and Playwright E2E coverage. |
| Change card status | `PATCH /api/v1/cards/{card_id}/status` | Activate/deactivate actions | API lifecycle tests and Playwright E2E coverage. |
| Reject manual EXPIRED status | Request validation | No manual EXPIRED action | API test; EXPIRED is derived from expiry. |
| Expiry validation | Card creation accepts ISO `YYYY-MM-DD`; shared parser also reads legacy `MM/YYYY` and `MM/YY` persisted values | Date input on issuance | API tests; authorization and status changes check expiry at operation time. |
| Cardholder and balance validation | Request schema | Issue form | API tests; trimmed nonblank cardholder and positive two-decimal balance. |

## Payment and merchant association

A transaction stores its merchant identifier. A card can transact with multiple merchants, so there is intentionally no permanent card-to-merchant ownership relation.

**Remaining domain-policy gap:** authorization currently validates that the merchant identifier is nonblank but does not verify that a corresponding merchant record exists or is ACTIVE. The product must decide whether unknown merchants are allowed and whether INACTIVE/SUSPENDED merchants should be blocked before adding enforcement. This is not silently treated as complete.

## Known follow-up items

1. Wire the merchant detail panel to `GET /api/v1/merchants/{merchant_id}` rather than only reusing list data.
2. Decide and test merchant existence/status policy at authorization.
3. Consider using server-side merchant search/filter parameters from the dashboard instead of filtering the loaded collection client-side.
4. Continue card lifecycle and payment integration regression as part of Day 9.

## Data boundaries

Cards and transactions are synthetic. The application must never accept or store real PAN/CVV/CVC data. Card numbers displayed by the API are masked synthetic identifiers.
