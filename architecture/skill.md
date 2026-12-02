---
name: surakshahub-architecture
description: Approved SurakshaHub architecture — service boundaries, ownership, communication paths and architectural rules. Read before adding/changing any service, endpoint, event, database table or dependency.
---

# SurakshaHub Architecture Skill

**Status:** APPROVED (v1.1, 2026-12-02 — adds assistant-service per ADR-0002). Diagram: `architecture/surakshahub-architecture.png`
(source `architecture.dot`). Changes require an ADR in `docs/decisions/` and explicit human approval.

## 1. System view
```
Browser (React SPA: CLIENT + ADMIN modules)
        │ HTTPS /api/v1/*  (Bearer JWT)
        ▼
api-gateway :8080 ── routes by path prefix ──► 9 domain services (FastAPI)
                                                │ each owns exactly one PostgreSQL database
                                                └─ publish/consume events on RabbitMQ topic exchange `surakshahub.events`
```

## 2. Service catalogue (the only approved services)
| # | Service | Port | Owns DB | Responsibility | Gateway prefix |
|---|---|---|---|---|---|
| 0 | api-gateway | 8080 | — | Single entry, JWT pre-validation, ADMIN-route pre-check, rate limiting, CORS, correlation ID, reverse proxy | `/api/v1/*` |
| 1 | auth-service | 8001 | `auth_db` | Credentials, registration, login, refresh/logout, role assignment, admin bootstrap | `/api/v1/auth` |
| 2 | customer-service | 8002 | `customer_db` | Customer profile, nominees | `/api/v1/customers` |
| 3 | catalog-service | 8003 | `catalog_db` | Insurance products (plans): CLIENT/public read, ADMIN CRUD | `/api/v1/catalog` |
| 4 | premium-calculation-service | 8004 | `calc_db` | Rating engine, quotes (authoritative premium) | `/api/v1/quotes` |
| 5 | policy-service | 8005 | `policy_db` | Purchased policy lifecycle | `/api/v1/policies` |
| 6 | payment-service | 8006 | `payment_db` | Premium payments via mock gateway, idempotency | `/api/v1/payments` |
| 7 | notification-service | 8007 | `notification_db` | Consumes events → in-app notifications + mock email/SMS log | `/api/v1/notifications` |
| 8 | admin-service | 8008 | `admin_db` | ADMIN-only dashboard KPIs and audit log built from events | `/api/v1/admin` |
| 9 | assistant-service | 8009 | `assistant_db` | Policy-document assistant (RAG): versioned wordings, clause retrieval, cited answers; prices via calc (ADR-0002) | `/api/v1/assistant` |

## 3. Communication
### Synchronous (REST over HTTP, service JWT with role `SERVICE`)
| Caller | Callee | Call | Why |
|---|---|---|---|
| premium-calculation | catalog | `GET /api/v1/catalog/products/{id}` | rating inputs (base rate, limits) |
| policy | premium-calculation | `GET /api/v1/quotes/{id}` | authoritative premium |
| policy | catalog | `GET /api/v1/catalog/products/{id}` | product name/category snapshot |
| payment | policy | `GET /api/v1/policies/{id}` | verify owner, status and amount |
| assistant | catalog | `GET /api/v1/catalog/products/{id}` | product name/active flag (ADR-0002) |
| assistant | policy | `GET /api/v1/policies/{id}` | caller's own policy + purchase date (ADR-0002) |
| assistant | premium-calculation | `POST /api/v1/quotes` | authoritative price for pricing questions, never retried (ADR-0002) |

No other synchronous edges are approved. Calls use `suraksha_common.http.ServiceClient`
(timeouts, bounded retries for idempotent GETs, circuit breaker).

### Asynchronous (RabbitMQ topic exchange `surakshahub.events`) — see `docs/event-catalog.md`
| Event | Producer | Consumers |
|---|---|---|
| `user.registered` | auth | customer, notification, admin |
| `catalog.plan.changed` | catalog | admin, assistant |
| `policy.created` | policy | admin |
| `policy.issued` | policy | notification, admin |
| `policy.cancelled` | policy | notification, admin |
| `payment.completed` | payment | policy, notification, admin |
| `payment.failed` | payment | policy, notification, admin |

## 4. Purchase saga (happy path)
1. CLIENT `POST /quotes` → calc returns quote (stored, valid 30 days).
2. CLIENT `POST /policies {quote_id}` → policy fetches quote + product, creates `PENDING_PAYMENT`, emits `policy.created`.
3. CLIENT `POST /payments {policy_id}` + `Idempotency-Key` → payment fetches policy, checks owner/status, charges `policy.premium_amount` (never a client amount), emits `payment.completed`.
4. policy consumes `payment.completed` → `ACTIVE`, assigns policy number, emits `policy.issued`.
5. notification + admin consume events.
Failure: `payment.failed` → policy stays `PENDING_PAYMENT` (customer may retry); notification informs user.

## 5. Technology stack (approved — nothing else without an ADR)
- **Backend:** Python 3.12, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2 (sync), PyJWT, bcrypt, httpx, pika (RabbitMQ), uvicorn. assistant-service only: `anthropic` SDK (Claude); optional Voyage AI embeddings over HTTPS (ADR-0002).
- **Data:** PostgreSQL 16 (prod/dev), SQLite in-memory for unit tests only. RabbitMQ 3.13.
- **Frontend:** React 19, TypeScript 5 (strict), Vite 7, React Router 7. No UI framework; plain CSS.
- **Quality:** ruff (lint+format), mypy, pytest(+cov), jsonschema (contract tests), ESLint, tsc, Vitest, Testing Library.
- **Security:** Snyk (Open Source, Code/SAST, Container, IaC), gitleaks (secrets).
- **Delivery:** Docker, docker-compose (local/dev), GitHub Actions with environments `development`, `testing`, `production`.

## 6. Architectural rules (enforced by review + `scripts/check_architecture.py`)
1. A service reads/writes **only its own database**. No shared tables, no cross-DB joins.
2. Services never import each other's code. Shared code lives only in `backend/libs/suraksha-common`.
3. Only the sync edges in §3 are allowed; new edges need an ADR.
4. Events use the envelope in `docs/event-catalog.md`; consumers are idempotent (dedupe by `event_id`).
5. Every service enforces auth itself; never trust the gateway alone.
6. Money flows only from server-side computation (calc → policy → payment).
7. All public routes are under `/api/v1`; breaking changes need `/api/v2`.
8. Every service has: `/health`, `/ready`, Dockerfile, spec, tests, `CLAUDE.md`.

## 7. Implemented vs planned
| Item | Status |
|---|---|
| 10 services listed above | Implemented — unit/API/contract tests pass; Docker images + compose e2e **not yet executed** (see `docs/verification-status.md`) |
| Transactional outbox for events | **Planned** — today events publish after DB commit (at-most-once on crash) |
| Prometheus metrics / OpenTelemetry tracing | **Planned** — correlation-ID logging implemented |
| Kubernetes manifests | **Planned** — deploy jobs are placeholders requiring environment config |
| pgvector for clause search; PDF document upload | **Planned** — today vectors are JSON + Python cosine; uploads are text/Markdown |
