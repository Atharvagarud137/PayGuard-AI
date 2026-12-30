# PayGuard-AI technology stack

## Current stack status (30 December 2026)

This status supersedes the older dated snapshot below.

- **Database migrations:** current repository head is revision **013** (`013_transaction_lifecycle_integrity`), following merchant revision 010, payment scheme revisions 011–012 and transaction lifecycle revision 013.
- **Dashboard:** React/TypeScript/Vite includes Overview, Transactions, Cards, Merchants, Payment Schemes and scenario workflows. Card detail includes merchant activity derived from transaction history.
- **API routing:** the frontend uses `/api/backend/*`. Vite proxies this locally; the hosted Vercel proxy attaches `X-API-Key` server-side using environment variables.
- **Container development:** Docker Compose is implemented and documented for local synthetic-data development. It is not a production deployment configuration.
- **Testing:** run [#382](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686032928) passed 356 Python unit/API tests, 20 PostgreSQL integration tests and 15 Playwright E2E tests. Run [#383](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/52686301083) passed all three CI jobs for the subsequent documentation commit.

AI RCA and AI test generation remain unimplemented/deferred. No PCI DSS compliance or production payment capability is claimed.


**Status date: 15 December 2026.** Version ranges below come from the repository manifests. CI versions are noted separately; dependencies are not all pinned to one exact patch release.

## Backend and persistence

| Technology | Role | Status |
|---|---|---|
| Python | Backend and test language | Implemented; CI uses Python 3.12 |
| FastAPI | REST API and request validation | Implemented |
| Pydantic | Request/response models | Implemented |
| Uvicorn | ASGI server | Implemented |
| SQLAlchemy | ORM and database sessions | Implemented (`>=2.0,<3.0`) |
| psycopg 3 | PostgreSQL driver | Implemented (`>=3.2,<4.0`) |
| PostgreSQL | Durable payment, event, audit and idempotency state | Implemented; CI uses PostgreSQL 16 |
| Alembic | Schema migrations | Implemented; current migration head is `013_transaction_lifecycle_integrity` |
| python-dotenv | Environment configuration dependency | Present in requirements |

The backend is a modular monolith. Payment services depend on repository interfaces; the active API wiring uses PostgreSQL repositories.

## Payment reliability components

| Component | Role | Status |
|---|---|---|
| Decimal monetary handling | Avoid binary floating-point money arithmetic | Implemented |
| Transaction state machine | Validate lifecycle transitions | Implemented |
| PostgreSQL row locks | Serialize card balance and transaction lifecycle mutations | Implemented and covered by PostgreSQL tests |
| Transaction-scoped advisory locks | Serialize requests sharing an idempotency key | Implemented |
| Idempotency records | Store request fingerprints and original responses | Implemented for authorization, capture, settlement and refund |
| Database constraints | Enforce selected monetary and relational invariants | Implemented |
| Audit hash chain | Sequence, previous hash and event hash | Implemented |
| Audit mutation triggers | Reject ordinary update/delete/truncate | Implemented |
| Failure simulation | Deterministic technical failures | Development/test only |

## Security components

Implemented controls include environment-driven settings, service/admin API-key checks, explicit CORS origins, test-only route gating, safe validation/unexpected-error responses, log/audit redaction, request-body limits and response security headers.

Not implemented: per-user identity/RBAC, tenant isolation, key rotation/revocation, an external secret manager, built-in rate limiting, HSM/tokenization, WAF, metrics and distributed tracing. HTTPS and gateway-level rate limiting are deployment responsibilities.

## Dashboard and frontend

| Technology | Role | Status |
|---|---|---|
| React | UI library | Implemented; package range `^19.2.8` |
| TypeScript | Frontend language | Implemented; package range `~6.0.2` |
| Vite | Development server and build | Implemented; package range `^8.3.8` |
| Oxlint | Dashboard lint script | Configured and enforced in CI |
| Node.js | Frontend runtime | CI uses Node.js 22 |

The dashboard includes overview, cards, transactions, merchants, payment schemes and scenario workflows. Its API client uses the same-origin `/api/backend/*` path. Vite proxies this locally; the hosted Vercel proxy attaches the service key server-side. This is a shared-service-key portfolio deployment, not per-user authentication or RBAC.

## Test and CI stack

| Technology | Role | Status |
|---|---|---|
| pytest | Unit and API/PostgreSQL integration tests | Implemented; requirement range `>=8,<10` |
| HTTPX / FastAPI TestClient | API calls and application tests | Implemented |
| Playwright + pytest-playwright | Chromium E2E automation | Implemented |
| GitHub Actions | Python/API, E2E and dependency-audit jobs | Implemented |
| pip-audit | Python dependency vulnerability audit | Implemented in CI |
| npm audit | Dashboard dependency vulnerability audit | Implemented in CI |

The latest verified implementation run is [run #164](https://github.com/Atharvagarud137/PayGuard-AI/actions/runs/49458469378), on 15 December 2026:

- Python unit/API: 275 passed, 1 warning.
- Playwright E2E: 6 passed, 2 warnings.
- Dashboard Oxlint: 0 warnings and 0 errors.
- Python dependency audit: passed; no known vulnerabilities reported.
- JavaScript `npm audit`: passed; zero vulnerabilities reported.

Remaining non-blocking warnings are the Starlette TestClient/httpx deprecation, a pytest fixture deprecation and transitive Node dependency deprecations. The workflow actions now use Node 24-compatible releases; the previous GitHub Actions Node 20 runtime warning is gone.

## Not currently implemented

- AI RCA, LLM orchestration, embeddings, ChromaDB and AI test generation.
- OpenTelemetry tracing, metrics and structured failure-artifact storage.
- Production-grade container orchestration. Docker Compose is implemented for local synthetic development; it is not a production deployment configuration.
- Selenium automation. Playwright is the active browser test framework; Selenium is not in the current requirements.
- Per-user dashboard authentication, RBAC and tenant isolation.

## Dependency policy

Use `requirements.txt` and `dashboard/package-lock.json` as the authoritative dependency inputs. CI installs the Python ranges from requirements and uses `npm ci` for the lockfile. Dependency audit results describe the state at the time of the run and must be refreshed regularly.

No PCI DSS compliance, production payment capability or regulatory certification is claimed.


## Remaining stack additions (planned; not implemented)

| Component | Intended use | Status |
|---|---|---|
| Scenario schema/model | Typed definitions, steps and assertions | Implemented |
| Scenario runner | Orchestration and run lifecycle | Implemented; caller-injected handlers |
| Structured evidence/report schema | Timeline, assertions and exports | Implemented for persisted evidence and versioned JSON reports |
| Durable webhook worker/outbox | Simulated event delivery, bounded retries, ordering and signing | Implemented; stale in-progress recovery and automated redrive remain open |
| Concurrency harness | Barrier-controlled indexed workers, bounded waits and Event-coordinated race staging | Implemented in test suite (`tests/concurrency.py`); test-only, not application runtime code |
| CLI | Run/list/replay/export scenarios | Planned |
| Sample merchant integration | End-to-end observable integration target | Planned |
| Docker Compose | One-command local setup | Planned |
| AI evidence analysis | Advisory summaries/hypotheses, later phase | Deferred |

The 30-day roadmap deliberately does not add LangChain, LangGraph, embeddings, ChromaDB or an agent. AI adoption must be justified by a deterministic evidence pipeline and evaluation data.
