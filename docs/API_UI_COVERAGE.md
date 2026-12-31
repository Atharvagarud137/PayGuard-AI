# API-to-UI Coverage Matrix

## Current-head update (30 December 2026)

The card detail workflow fetches the selected card, its transaction history and merchant records. The dashboard derives merchant activity from transaction merchant IDs and displays merchant name/ID, status, transaction count and latest activity. One card may therefore show multiple merchants; there is no permanent card-to-merchant ownership relation.

The regression test `test_card_details_show_all_transaction_merchant_associations` was added in `tests/e2e/test_cards.py`. Day 6 CI run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928) passed 15 Playwright E2E tests, 356 Python unit/API tests and 20 PostgreSQL integration tests. Day 7 card-issuance validation was verified on commit [`4af2f56`](https://github.com/Atharvagarud137/PayGuard-AI/commit/4af2f5691895c93b9d9ba9cd8e62893d0ec2ebcd) by CI [run #397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574): 363 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests passed; dashboard lint/build and both dependency audits passed.

The merchant detail panel still needs a dedicated fetch from `GET /api/v1/merchants/{merchant_id}` if that is the intended product behavior. Merchant existence/status enforcement during authorization also remains a policy decision. Do not silently treat either as complete.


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
| Expiry validation | New card creation accepts only exact `YYYY-MM-DD` dates that are valid calendar dates and not in the past; shared parser retains legacy `MM/YYYY` and `MM/YY` support for existing stored records | Date input with a dynamic minimum of today | API tests reject noncanonical, impossible and past dates; authorization and status changes check expiry at operation time. |
| Cardholder and balance validation | Request schema and form validation | Issue form | API tests cover trimming, blank/overlong names, positive finite balance and two-decimal precision; UI uses required fields, `min=0.01` and `step=0.01`. |
| Synthetic-data boundary | Strict request model | Issue form | PAN/CVV/CVC fields are not rendered; extra sensitive fields are rejected with HTTP 422 and submitted values are not echoed. |

## Day 7 card-issuance verification

The card issuance form exposes only cardholder name, configured network, initial balance and expiry date. The browser enforces required fields, a positive balance with `step=0.01`, and an expiry-date minimum set to the user's local current date. The API independently enforces a trimmed nonblank cardholder name (maximum 255 characters), supported network, finite positive two-decimal balance, exact canonical `YYYY-MM-DD` format, valid calendar date and non-past expiry. Extra fields are forbidden; real PAN/CVV/CVC data must never be submitted.

CI [#397](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52801269574) passed 363 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests, plus dashboard lint/build and dependency audits. Both Vercel deployment status checks passed for implementation commit `4af2f5691895c93b9d9ba9cd8e62893d0ec2ebcd`. A read-only hosted smoke test on 30 December 2026 confirmed the dashboard and issue form rendered, the expiry minimum was `2026-12-30`, balance precision was `0.01`, and no PAN/CVV/CVC inputs were present. No hosted card was created during that smoke test.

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

## Day 8 card lifecycle regression update

Card status lifecycle already supports ACTIVE ↔ INACTIVE through `PATCH /api/v1/cards/{card_id}/status`; clients cannot manually set EXPIRED, and an expired card cannot be reactivated. Day 8 closes a consistency gap: the list endpoint previously returned the persisted status without deriving expiry, while the detail endpoint already derived EXPIRED. Both list and detail reads now apply the same expiry projection. The projection is read-only and does not persist a status mutation. New API regressions verify expired cards appear as EXPIRED in the list and that detail reads do not mutate the stored ACTIVE/INACTIVE status. Authorization continues to enforce expiry independently.

Day 8 exact-commit CI run #413 passed all three required jobs, and both Vercel checks succeeded for commit `f3cba9a988e06f4f817e469f8f25fbe35c189a40`.

The Day 8 Playwright card lifecycle regression now exercises both directions in the dashboard: Deactivate Card changes the detail status to INACTIVE, then Activate Card restores ACTIVE. The test also confirms the corresponding action label changes. Existing service-key tests cover protection of card list, detail and status-update endpoints; existing card-detail E2E coverage confirms only a masked identifier is displayed and no PAN/CVV/CVC form fields are present.



## Day 9 card lifecycle regression coverage

The Day 9 API regression increment verifies two edge conditions: an expired card persisted as INACTIVE is presented as EXPIRED by the list endpoint without changing the database value, and a card expiring today remains ACTIVE in both list and detail responses. Existing coverage remains in place for manual EXPIRED rejection, expired-card reactivation rejection, ACTIVE/INACTIVE transitions, masked identifiers, absence of PAN/CVV/CVC form inputs and service-key protection of card routes. No new UI behavior or hosted write operation is introduced in this increment.

Implementation commit: `0ed4fd898b07dd9d871d114c42cbf32fa4ad3a60`. The regression tests are included in exact-commit CI #443 for `5033e338ebba7ae12ac3891773987ff2b4957611` and passed; both Vercel checks succeeded for that exact commit.



## Hosted dashboard acceptance update (31 December 2026)

The user reports that the following hosted checks passed using controlled synthetic data where applicable. These results are user-confirmed and were not independently observed in this session; no screenshots, browser trace, console export or accessibility report was supplied.

| ID | Dashboard area / concern | Hosted result | Evidence qualification |
|---|---|---|---|
| HOST-01 | Merchant creation, editing and persistence | Passed (user-confirmed) | Hosted CRUD/persistence acceptance reported by user. |
| HOST-02 | Transaction workflows | Passed (user-confirmed) | Synthetic-record workflow acceptance reported by user. |
| HOST-03 | Responsive layout | Passed (user-confirmed) | Mobile and tablet widths; exact dimensions not recorded. |
| HOST-04 | Keyboard navigation and accessibility | Passed (user-confirmed) | Not a formal WCAG audit. |
| HOST-05 | Browser console and network inspection | Passed (user-confirmed) | No exported diagnostics attached. |
| HOST-06 | Hosted API failure and recovery | Passed (user-confirmed) | Failure/recovery trace not attached. |

The six checks are recorded as **6/6 user-confirmed hosted acceptance passes**. They do not imply that every browser, viewport, assistive technology or failure mode has been tested. They also do not close the separate merchant-detail API wiring or merchant authorization-policy decisions documented above.

Exact-commit automation: [CI run #426](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52904751494) passed 367 Python unit/API tests, 20 PostgreSQL integration tests and 16 Playwright E2E tests; dashboard lint/build and both dependency audits passed. Both Vercel checks succeeded for commit `6b75a3b9721fc26828175b738965df4d445323b7`.


## Payment scheme catalogue UI regression

| Surface | Automated coverage | Expected result |
|---|---|---|
| Navigation and listing | Playwright `tests/e2e/test_payment_schemes.py` | Payment Schemes page loads and displays all six seeded profiles. |
| Card-type filter | Playwright | CREDIT filter returns only credit profiles. |
| Network filter | Playwright | RuPay + CREDIT returns the RuPay Credit profile. |
| Configuration detail | Playwright | Detail shows domestic market, credit-line funding and configured transaction types. |
| API read boundary | API/security and PostgreSQL privilege tests | List/detail require service key outside test mode; runtime database role has SELECT only on the catalogue. |

Automated scheme listing/filter/detail UI coverage passed in CI #452 (17 Playwright E2E tests total), including exact result-counter assertions for all card-type, network and combined filters. A read-only hosted browser session confirmed the six profiles, filtered card sets and RuPay Credit detail panel. The hosted browser automation also reported a result-counter text mismatch (remaining at `6 results`); this conflicts with the current React source and passing Playwright assertions and remains unconfirmed pending direct browser instrumentation. No hosted data mutations were performed; DevTools console/network and tablet/mobile viewport checks were not available.


## Day 11 payment-scheme API/UI boundary audit (31 December 2026)

| Capability | API / persistence | Dashboard | Evidence / status |
|---|---|---|---|
| Read synthetic scheme catalogue | GET list/detail; payment_schemes table | Payment Schemes listing and read-only configuration detail | Existing API, PostgreSQL privilege and Playwright coverage; Day 10 exact-commit CI #453 passed. |
| Scheme-based card/transaction eligibility | Not implemented; no card/transaction scheme_id relation and payment service does not consult catalogue configuration | No eligibility or routing control | Explicitly out of current scope; catalogue transaction types are descriptive metadata only. |
| Scheme routing or merchant-scheme mapping | No API/model relation | No UI workflow | Not implemented and not implied by the catalogue. Requires an approved product/domain contract. |

The Day 11 audit confirmed that the dashboard presents the catalogue for inspection only. It does not configure a live network connection or influence payment mutation outcomes. No code or migration change was required.


## Day 12 scheme integration requirements coverage

| Capability | Current contract | Day 12 decision |
|---|---|---|
| Catalogue list/detail/filter | Read-only scheme endpoints and dashboard | Existing behavior retained. |
| Select scheme for a payment | No request field or selection UI | Not implemented; no inferred selection. |
| Card/profile compatibility | Card stores network independently; no profile FK | No runtime check. |
| Merchant/profile eligibility | No merchant-scheme relation or policy | Not implemented. |
| Operation/profile compatibility | Catalogue transaction labels are descriptive | No mapping to authorization/capture/settlement/refund. |
| Rejection/error presentation | No scheme compatibility errors | No new UI/API error state. |
| Scenario evidence/replay | No selected profile snapshot | No profile-dependent replay behavior. |

The dashboard continues to expose the catalogue for inspection only. The requirements for any future integration are in [Payment Scheme Integration Requirements](PAYMENT_SCHEME_INTEGRATION_REQUIREMENTS.md). No UI, API or persistence changes were made on Day 12.
