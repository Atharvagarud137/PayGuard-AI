# API-to-UI Coverage Matrix

Last reviewed: 27 December 2026

This document maps implemented API capabilities to dashboard workflows. It distinguishes an available API from a user-facing workflow; one does not imply the other.

## Merchant management

| Capability | API | Dashboard | Verification |
|---|---|---|---|
| List merchants | `GET /api/v1/merchants` | Merchants page | Integration and browser smoke tests |
| Search by name or ID | `GET /api/v1/merchants?q=...` | Client-side search | API behavior and UI interaction |
| Filter by status | `GET /api/v1/merchants?status=ACTIVE` | Status filter | API behavior and UI interaction |
| Retrieve one merchant | `GET /api/v1/merchants/{merchant_id}` | Existing list/edit view uses list data | API integration test; dedicated detail screen not implemented |
| Create merchant | `POST /api/v1/merchants` | Create form | Integration and browser tests |
| Update name/status | `PATCH /api/v1/merchants/{merchant_id}` | Edit form | Integration and browser tests |

Search and status filtering are available in the API and dashboard. The dashboard still does not provide a separate merchant detail page.

## Card management

| Capability | API | Dashboard | Verification |
|---|---|---|---|
| List cards | `GET /api/v1/cards` | Cards page | API and browser tests |
| Issue synthetic card | `POST /api/v1/cards` | Issue Card form | API and browser tests |
| Validate network and amount | Request schema | Form plus API validation | API tests |
| Validate expiry | ISO `YYYY-MM-DD`, not in the past | Date input | API tests |
| Retrieve one card | Not implemented as a dedicated endpoint | Card details shown in list cards | Gap |
| Change card status | Not implemented as a dedicated management endpoint | No status action | Gap |

## Payment and merchant association

Transactions store a merchant identifier. This is a transaction-level reference, not a one-to-one card-to-merchant association. A card can be used with multiple merchants. Do not introduce a permanent card/merchant ownership relationship without a separately approved domain requirement.

The authorization path must continue to reject non-active cards. Merchant existence and merchant status enforcement should be treated as a separate payment-domain change with regression tests, not inferred from the presence of a merchant ID field.

## Known gaps remaining after this review

1. Dedicated merchant detail screen.
2. Dedicated card detail endpoint and screen.
3. Controlled card status management endpoint and dashboard actions.
4. Explicit, tested merchant-existence/status policy during authorization.
5. Automated end-to-end tests for merchant search and status filtering.

## Safety and data boundaries

All cards and transactions are synthetic. The application stores masked card-number representations, not real PANs. Do not add real card credentials or production payment data to tests, fixtures, logs, screenshots, or documentation.
