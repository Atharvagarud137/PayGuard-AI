# Payment Scheme Integration Requirements and Compatibility Decisions

## Purpose

This document defines the minimum domain contract that must exist before PayGuard-AI may use a synthetic payment-scheme profile to constrain or classify a payment workflow. It is a requirements and decision record, not an implementation specification for live network connectivity.

PayGuard-AI remains a synthetic Payment Integration Reliability Lab. The current six-profile catalogue is descriptive and read-only. This document does not authorize real Visa, Mastercard or RuPay connectivity, network certification, production payment processing, or handling of real card data.

## Current-state facts

- The catalogue contains synthetic Visa, Mastercard and RuPay debit/credit profiles.
- Scheme endpoints expose read-only list and detail operations.
- Card records store a network value independently. They do not reference a scheme profile.
- Transactions do not store a scheme identifier.
- No merchant-to-scheme relationship exists.
- Payment execution does not resolve a scheme profile or consult `configuration.transaction_types` during authorization, capture, settlement or refund.
- Catalogue status and configuration are therefore not payment authorization controls.

## Compatibility decision

**Decision for the current product:** scheme compatibility is not enforced at runtime. The catalogue remains informational. No scheme identifier is inferred from a card network, no merchant eligibility is assumed, and no transaction is rejected because of descriptive catalogue metadata.

In particular, do not infer that:
- `PURCHASE` means the existing authorization/capture/settlement sequence is scheme-integrated;
- `AUTHORIZATION_HOLD` is implemented as a distinct hold lifecycle;
- `REVERSAL` is equivalent to refund or an existing void operation;
- `REFUND` in a profile proves the refund workflow is network-specific or network-compliant;
- `ACTIVE` means a profile is available for real-world payment processing.

The current payment service supports its own synthetic lifecycle rules. Catalogue transaction-type labels are not aliases for those service operations.

## Compatibility dimensions requiring an explicit product decision

| Dimension | Questions that must be answered before enforcement | Current decision |
|---|---|---|
| Profile selection | Is a profile explicitly selected by a test scenario, derived from a synthetic card, or selected by a merchant configuration? What happens when selection is absent or ambiguous? | No selection mechanism. |
| Card compatibility | Must card network and card type match a profile exactly? How are GENERIC cards handled? | No profile lookup or enforcement. |
| Merchant eligibility | Can a merchant support multiple profiles? Are market, region and domestic/international flags merchant capabilities or profile descriptors? | No merchant-scheme relation or eligibility policy. |
| Transaction operation | What is the authoritative mapping between catalogue values and authorization, capture, settlement, refund, reversal and authorization-hold operations? | No mapping. Existing lifecycle operations remain independent. |
| Profile lifecycle | Does INACTIVE mean unavailable for new scenario runs only, or also affect existing/frozen runs? | Status is a catalogue filter only; no runtime behavior. |
| Geography | Which source supplies transaction/card/merchant region, and how are missing or conflicting regions handled? | No region-based compatibility check. |
| Failure semantics | What stable error code/status is returned for unsupported, inactive, mismatched or unknown profiles? Does rejection happen before any mutation? | No scheme-based rejection path. |
| Evidence | Must a scenario snapshot the selected profile ID and version/configuration so replay remains deterministic after catalogue changes? | No profile is selected or snapshotted by payment workflows. |
| Persistence | Is a profile reference required on a transaction, scenario step, or execution context? What is the retention and migration behavior? | No schema relationship or migration. |
| External integration | Which certified sandbox/provider contract, credentials, environment and network rules would be involved? | Out of scope; no live network adapter. |

## Required contract before a future implementation

A future proposal must provide all of the following before code or migrations begin:

1. **Selection source:** a typed, deterministic source for the profile identity, with explicit behavior for missing, unknown and ambiguous selection.
2. **Compatibility rules:** a versioned matrix covering card network/type, merchant capabilities, region and each supported operation. No compatibility may be inferred from a display label.
3. **Lifecycle semantics:** explicit treatment of ACTIVE/INACTIVE profiles, including in-flight transactions and replay of historical scenario runs.
4. **Operation mapping:** distinct definitions for purchase/authorization, capture, settlement, refund, reversal and authorization hold. Unsupported operations must not be silently treated as equivalent.
5. **Failure contract:** stable API/domain errors and a defined point before mutation at which compatibility rejection occurs.
6. **Atomicity and idempotency:** tests proving rejected requests do not change card balance, transaction state, lifecycle events, audit records, outbox rows or idempotency outcomes; successful requests preserve existing atomicity and replay guarantees.
7. **Evidence and replay:** record the selected profile identity and immutable configuration/version in the scenario execution snapshot if it can affect results.
8. **Authorization and data access:** least-privilege access to profile data; no browser-side secrets; no new write privilege for the runtime role unless separately justified.
9. **Migration and rollback:** reviewed schema migration, backfill/default strategy, rollback behavior and compatibility with existing synthetic records.
10. **Test plan:** unit, API, PostgreSQL integration, concurrency/idempotency and Playwright coverage for positive, negative, boundary and replay cases.

## Minimum test matrix for a future enforcement feature

| Scenario | Expected invariant |
|---|---|
| Valid explicitly selected profile and supported operation | The deterministic compatibility decision is recorded; existing payment invariants remain intact. |
| Unknown profile | Stable not-found/validation response; no payment or evidence mutation beyond explicitly documented rejection telemetry. |
| Inactive profile | Explicitly defined rejection or historical-run behavior; never silently treated as active. |
| Card network/type mismatch | Rejected before mutation if exact-match policy is approved. |
| Merchant not eligible | Rejected before mutation if merchant eligibility is approved. |
| Region missing/conflicting | Deterministic documented outcome; no guessed region. |
| Unsupported operation | Rejected distinctly; no aliasing between capture, settlement, refund, reversal or authorization hold. |
| Same-key retry | Same compatibility decision and idempotent response; no duplicate mutation. |
| Conflicting same-key retry | HTTP 409 under the existing idempotency contract; no second mutation. |
| Profile changes after scenario creation | Replay uses the documented snapshot/version policy, not silently changed catalogue data. |
| Concurrent profile deactivation and payment attempt | Outcome follows an explicit consistency/locking policy and is covered by PostgreSQL tests. |

## Non-goals and safety constraints

- No real card data, credentials or production transaction data.
- No live network routing, issuer/acquirer behavior, certification or payment settlement.
- No scheme-based approval/decline logic that claims to reproduce real network decisions.
- No arbitrary user-supplied code execution.
- No AI-selected profiles or AI-controlled payment mutations.

## Day 12 outcome

The current implementation remains unchanged. The integration prerequisites, compatibility dimensions and required future test evidence are now explicit. This is a design checkpoint only; it does not claim that scheme integration, compatibility enforcement or any new payment behavior has been implemented.
