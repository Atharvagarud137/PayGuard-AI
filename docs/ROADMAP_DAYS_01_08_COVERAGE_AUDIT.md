# Days 1–8 Audit and API-to-UI Coverage

## Current-head verification update (30 December 2026)

The Day 6 card detail and transaction-derived merchant activity implementation is complete. The dashboard fetches card details, transactions and merchant records, then displays all merchants represented in the selected card's transaction history. This preserves the domain rule that cards are not permanently owned by one merchant.

The regression test `test_card_details_show_all_transaction_merchant_associations` verifies a single card can show activity from multiple merchants through separate transactions. CI run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928) passed 356 Python unit/API tests, 20 PostgreSQL integration tests and 15 Playwright E2E tests, including this test. The subsequent documentation commit passed all three CI jobs in [run #383](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686301083). Both Vercel deployment status checks succeeded on the latest main commit.

The remaining merchant detail fetch and merchant existence/status authorization policy are separate open items; they do not invalidate the Day 6 card-activity implementation. Hosted deployment status is not equivalent to a complete hosted mutation-flow acceptance test.


**Last reviewed:** 28 December 2026  
**Repository:** `Atharvagarud137/PayGuard-AI`, branch `main`

This is a current-state audit, not a claim that every roadmap item is fully closed. Evidence is separated from remaining domain decisions.

## LinkedIn build-in-public schedule (updated 30 December 2026)

The first two PayGuard-AI posts are published. This schedule replaces the earlier deferral of LinkedIn activity until after the 30-day roadmap: the 30-day track is complete, and the project is now in its post-roadmap improvement phase.

| Post | Publication date | Theme | Editorial focus |
|---|---|---|---|
| 1 | 24 December 2026 | Project introduction | PayGuard-AI's purpose, deterministic-first approach, architecture, technology stack and synthetic-data boundary. **Published:** [Post 1](https://lnkd.in/p/dJAsCE2a). |
| 2 | 30 December 2026 | From architecture to working payment operations | Merchant management, transaction visibility, payment operations, scenario evidence and integration lessons. **Published:** [Post 2](https://lnkd.in/p/gpGXs2iK). |
| 3 | 3 January 2027 | Payment-domain modelling decision | Explain why merchant association belongs to a transaction rather than permanent card ownership; show how card activity is derived from transaction history and covered by regression testing. |
| 4 | 8 January 2027 | Reliability engineering under failure | Explain a focused technical example involving idempotency, ambiguous outcomes, stage-aware failure injection, webhook retries or concurrency. Use only behavior and test evidence verified in the repository. |
| 5 | 14 January 2027 | End-to-end product walkthrough | Demonstrate a complete synthetic workflow, the evidence it produces, the current architecture and honest limitations. Include current CI/deployment evidence only after checking the exact commit. |

### Publishing rules

- Treat dates as targets, not automatic publication actions. The user reviews and publishes every post; do not publish or schedule on the user's behalf without explicit authorization.
- Keep a gap of roughly 4–6 days between posts. If a milestone or verification gate slips, move the post rather than announcing unfinished work.
- Give each post one main engineering idea. Avoid repeating the project introduction, feature inventories or generic reliability claims.
- Prefer genuine application screenshots, a small architecture diagram or a focused test/evidence visual. Remove secrets, credentials, personal data and production-looking payment details; use synthetic data only.
- Verify the relevant commit, CI run and deployment state immediately before including test counts, security claims or hosted-demo claims. Clearly distinguish CI evidence from hosted workflow verification.
- Keep the project boundary explicit: PayGuard-AI is a synthetic payment integration reliability lab, not a payment processor, live network integration or PCI DSS-certified system.
- After each post, record its actual publication date and URL, then use comments and meaningful technical feedback to inform the next post. Do not invent or infer engagement metrics.

## Day-by-day status

| Day | Scope | Current status | Evidence and remaining work |
|---|---|---|---|
| 1 | Repository, API, models, dashboard and deployment audit | Complete as an initial audit | Architecture, API, database, test and deployment documentation reviewed. Revisit after material architecture changes. |
| 2 | API-to-UI mapping and gap identification | Complete as documentation; follow-ups remain | `docs/API_UI_COVERAGE.md` maps implemented routes to dashboard workflows and distinguishes direct API coverage from UI usage. |
| 3 | Merchant list, search, filtering and details | Implemented; minor integration gap | List, client-side search/filter, and merchant detail panel exist. API search/status filters have integration tests. Detail panel currently uses list data rather than fetching the individual merchant endpoint. |
| 4 | Merchant create/edit and backend validation | Complete | Create/update APIs, validation, dashboard forms, persistence and duplicate-ID rejection are covered. User previously confirmed hosted create/edit/persistence behavior. |
| 5 | Merchant status, associations and regression | Partially complete | ACTIVE/INACTIVE/SUSPENDED status and transaction-level merchant IDs exist. There is intentionally no permanent card-to-merchant relation. Authorization does not yet enforce merchant existence or ACTIVE status; policy decision remains open. |
| 6 | Card list, details and merchant associations | Implemented with domain boundary | Card list and detail API/UI exist. Cards are not permanently assigned to merchants because one card may transact with multiple merchants; merchant is recorded per transaction. |
| 7 | Synthetic card creation and validation | Complete for current contract | Creation validates cardholder name, network, positive monetary balance and ISO expiry date. Masked synthetic identifiers are preserved. Legacy stored expiry formats are parsed for compatibility. |
| 8 | Card status, expiry and lifecycle | Implemented; regression coverage added | Status API/UI supports ACTIVE/INACTIVE; EXPIRED is derived and cannot be manually set. Expired cards cannot be reactivated. Authorization checks status and expiry. API and Playwright lifecycle tests cover core paths. |

## Domain decisions

1. **Merchant association is transaction-level.** Do not add a card-to-merchant ownership relation or FK. A card may transact with multiple merchants.
2. **Merchant authorization policy remains unresolved.** Current authorization requires a nonblank merchant ID but does not require a matching ACTIVE merchant record. Decide whether unknown merchants are allowed and whether INACTIVE/SUSPENDED merchants should block new authorizations before changing behavior.
3. **Expiry is checked at use time.** Authorization and card status changes must parse both current ISO dates and legacy persisted `MM/YYYY` or `MM/YY` values. Creation accepts ISO `YYYY-MM-DD`.
4. **EXPIRED is derived.** Users cannot manually set EXPIRED, and an expired card cannot be reactivated. Replacement is the supported path.
5. **Synthetic data only.** Do not add real PAN, CVV/CVC, or production payment credentials.

## Verification evidence

- GitHub Actions run [#329](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52287547344) passed on commit `d7faa4b36704f1cd013058653d5c96025057260a`. All three jobs passed: Python unit/API/PostgreSQL integration, dashboard lint/build/Playwright E2E, and dependency security audit.
- Subsequent changes to the shared expiry parser use in the card status endpoint, add a legacy-expiry lifecycle test, and refresh these documents. Their own CI run must pass before the new repository head is considered verified.
- CI uses an isolated PostgreSQL database and does not prove the production Neon schema or hosted Vercel workflows.
- User previously confirmed the merchant create/edit flow on the hosted dashboard after applying migration 010. Hosted card detail/status workflows have not yet been independently verified after their latest implementation.

## Day 9: masking, access restrictions and card-management E2E (existing coverage)

The agreed Day 9 scope is card-number masking, access restrictions and card-management browser tests.

Implemented on the current branch:

- Dashboard masking now normalizes the displayed card identifier to the last four digits, even if an API response unexpectedly contains more digits. Both card list and detail views use the masking function.
- Card issuance rejects undeclared PAN/CVV/CVC fields through strict request validation. The card model and persistence schema contain no CVV field.
- Card list, detail and status routes are protected by the service API-key dependency. A new API test checks unauthenticated requests are rejected and authenticated requests succeed.
- Playwright coverage checks the issuance form has no PAN/CVV/CVC inputs, and verifies a masked card identifier appears in card details while exercising deactivate/reactivate controls.
- Card expiry checks use the shared parser for legacy persisted formats in the status endpoint.

Hosted checks observed on 28 December 2026:

- Dashboard loads at the hosted Vercel URL and shows the current overview.
- Same-origin proxy health endpoint returns the backend liveness response.
- Protected card list and card detail endpoints return card records through the dashboard proxy, with card numbers masked.
- Direct backend card-list access without the service key returns HTTP 401, as intended.
- A hosted status mutation was not performed during this read-only verification.

The Day 9 implementation was subsequently verified in later CI runs. The latest detailed implementation baseline is run #382 (391 tests passed across Python unit/API, PostgreSQL integration and Playwright E2E suites); the later documentation commit passed all jobs in run #383. CI does not prove hosted mutation workflows.

## Outstanding items

- Wire merchant detail UI to its detail API.
- Make and document the merchant existence/status authorization decision.
- Verify latest Vercel deployment and hosted workflows after CI completes.

These are explicit follow-ups, not hidden assumptions that Days 1–8 are fully complete.


## Day 10: India-first payment scheme catalogue foundation

**Scope:** Read-only catalogue listing, scheme detail and initial configuration persistence.

Implemented on 28 December 2026:

- Added PostgreSQL `payment_schemes` table through Alembic revision `011_payment_scheme_catalogue`.
- Seeded six distinct product-level profiles: Visa Debit, Visa Credit, Mastercard Debit, Mastercard Credit, RuPay Debit and RuPay Credit.
- Modelled network code separately from card type. Debit profiles use `BANK_ACCOUNT`; credit profiles use `CREDIT_LINE`.
- Added market scope, primary region, domestic/international capability flags, active status and JSONB configuration.
- Added database constraints for valid card types, scope, funding model, status and funding/type consistency.
- Runtime database role receives SELECT only. Catalogue changes are migration-managed for this milestone; no public write endpoint is exposed.
- Added protected API endpoints: `GET /api/v1/schemes` with card-type/network/status filters and `GET /api/v1/schemes/{scheme_id}`.
- Added a Payment Schemes dashboard page with filters, catalogue cards and a read-only configuration detail panel.
- Scheme records are synthetic capability profiles, not actual network integrations, certifications or scheme-rule implementations.
- RuPay credit-on-UPI is explicitly not included as a card-network transaction type; UPI is a separate payment method.

**Verification boundary:** CI validates migration and catalogue behavior in isolated PostgreSQL. The current repository migration head has advanced through revision 013. Both Vercel projects report successful deployment for main commit 3ff4b2e; that status does not independently prove all hosted catalogue workflows or production operations.

**Architecture boundary:** Do not link a scheme record directly to a specific merchant. Scheme eligibility and routing are separate concerns and should be introduced only when later transaction-routing requirements define them.


## Day 9 follow-up: expiry boundary and read-only list regression

The Day 8 implementation already established consistent derived expiry status in card list and detail responses. Day 9 adds focused regression coverage rather than reimplementing masking, service-key protection or the dashboard lifecycle controls:

- An expired card persisted as INACTIVE is reported as EXPIRED by the list endpoint, while a database refresh confirms the stored status remains INACTIVE.
- A card whose expiry date is today remains ACTIVE in both list and detail responses under the current date-level expiry rule.
- Existing tests continue to cover rejection of manual EXPIRED, rejection of reactivation after expiry, ACTIVE/INACTIVE transitions, and masked detail identifiers. Existing security tests cover service-key protection for list, detail and status routes.

Implementation commit: `0ed4fd898b07dd9d871d114c42cbf32fa4ad3a60`. Exact-HEAD CI and Vercel verification are pending. This increment does not perform hosted card creation or status mutations; those remain in the controlled hosted acceptance phase.
