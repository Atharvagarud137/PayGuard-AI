# Days 1–8 Audit and API-to-UI Coverage

**Baseline:** `main` at `40a5af122405e16e66d6326be6dd9cc6be3251b9`  
**Purpose:** Record the verified state of the first eight roadmap days and prevent incomplete work from being treated as done.

## Status summary

| Day | Scope | Status | Evidence / remaining work |
|---|---|---|---|
| 1 | Repository, API, models, dashboard and deployment audit | Complete as an initial audit | Existing architecture, API, test and deployment documentation reviewed. Revisit after each domain change. |
| 2 | API-to-UI coverage map and gap identification | Partial | This document establishes the first explicit coverage matrix. Add automated UI-level coverage for any uncovered routes. |
| 3 | Merchant list, search, filtering and details | Partial | Merchant list, client-side search and status filtering exist. A dedicated read-only merchant detail view is not established. |
| 4 | Merchant create/edit and backend validation | Complete | Create, get, update APIs and dashboard form exist; user previously confirmed create/edit/persistence and invalid/duplicate rejection. |
| 5 | Merchant status, associations and regression | Partial | Status values ACTIVE/INACTIVE/SUSPENDED are supported. Transaction merchant IDs are currently nullable string references without a database FK. Do not add a permanent card-to-merchant relation: cards may transact with multiple merchants. Define merchant existence and inactive/suspended authorization policy before enforcing it. |
| 6 | Card list, details and merchant associations | Partial | Card listing and issuance are present. Dedicated card detail and card-to-merchant association are not established. Transaction-level merchant linkage is the domain-appropriate default. |
| 7 | Synthetic card creation and validation | Partial | Card network, positive balance and ISO expiry date validation exist. Confirm cardholder trimming/blank rejection, expiry boundary semantics and masked-number invariants with tests. |
| 8 | Card status, expiry and lifecycle | Partial | Card status enum includes ACTIVE, INACTIVE and EXPIRED. A complete controlled status-management API and UI workflow have not been verified. Authorization must reject inactive and expired cards regardless of stored status. |

## API-to-UI coverage matrix

| Capability | Backend | Dashboard | Verification |
|---|---|---|---|
| Dashboard summary | `GET /api/v1/dashboard/summary` | Overview | CI and prior hosted response confirmed; frontend field mapping corrected in commit `486bbbfa`. |
| Merchant collection | `GET /api/v1/merchants` | Merchants list | Existing; query/filter behavior needs endpoint-level coverage review. |
| Merchant creation | `POST /api/v1/merchants` | Add Merchant form | Existing; previously smoke-tested by user. |
| Merchant detail | `GET /api/v1/merchants/{merchant_id}` | No dedicated detail screen verified | UI gap. |
| Merchant update | `PATCH /api/v1/merchants/{merchant_id}` | Edit form | Existing; proxy PATCH support added in `c83485d`. |
| Card collection | `GET /api/v1/cards` | Cards list | Frontend service exists; verify route and DB behavior in API tests. |
| Card creation | `POST /api/v1/cards` | Issue Card form | Existing; issuance tests cover core validation. |
| Card detail | Not verified | No detail view verified | Gap. |
| Card status update | Not verified | No status action verified | Gap. |
| Transaction collection/detail | Existing transaction endpoints | Transactions page | Existing lifecycle UI; extend card/merchant regression coverage. |

## Domain decisions

1. **No permanent card-to-merchant ownership or one-to-one FK.** A card can be used at multiple merchants. Keep merchant linkage on each transaction.
2. **Merchant validity must be explicit.** Before enforcing merchant FK or rejecting inactive merchants, decide whether historical transaction rows may reference deleted merchants and whether suspended/inactive merchants block new authorization. Prefer soft status changes and immutable historical references.
3. **Expiry must be checked at authorization time.** Persisted status alone is insufficient because a card can become expired after issuance.
4. **Card lifecycle transitions must be explicit.** Do not allow arbitrary status changes or reactivation of an expired card without a defined reissue/renewal rule.
5. **Synthetic card data only.** Never store real PAN or CVV. Preserve masked card number output.

## Remaining implementation work before Days 1–8 can be closed

- Add merchant detail UI or explicitly remove it from the accepted Day 3 scope.
- Add card detail endpoint and dashboard view.
- Add card status update endpoint with a transition policy and tests.
- Add authorization tests for inactive and date-expired cards.
- Add merchant reference validation policy and regression tests without introducing a card-to-merchant FK.
- Add API-to-UI integration/E2E coverage for the above workflows.
- Run local full test suite, dashboard lint/build/E2E, CI, then hosted smoke tests against the deployed commit.

## Verification policy

A green GitHub Actions run proves the CI workflow passed for its commit. It does not prove the production database has the expected schema or that the hosted dashboard works end-to-end. Production migration state and hosted workflows must be verified separately.

**Current conclusion:** Days 1 and 4 have evidence of completion; Days 2, 3, 5, 6, 7 and 8 remain partial. This document records the gaps; it does not claim to close them.
