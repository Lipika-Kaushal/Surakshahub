# Testing Strategy

| Level | Where | Tooling | Runs in CI | What it proves |
|---|---|---|---|---|
| Unit | `backend/services/*/tests/test_*service*.py`, `frontend/src/**/*.test.ts(x)` | pytest, Vitest | every push | business rules: premium math, state transitions, validation |
| API (component) | `backend/services/*/tests/test_api.py` | pytest + FastAPI TestClient, SQLite, `InMemoryEventBus`, fake clients | every push | endpoints, auth/RBAC, error bodies, events emitted |
| Contract — provider | `tests/test_contract.py` in each service | compares `app.openapi()` to `contracts/openapi/<svc>.json` | every push | API didn't drift from committed contract |
| Contract — consumer | `tests/test_contract.py` in calling services | jsonschema validation of fake payloads against provider schema | every push | our fakes match the real provider shape |
| Security (unit) | `test_security.py` per service + common lib tests | pytest | every push | missing/invalid/expired/wrong-role tokens, IDOR returns 404, SQLi strings handled as data |
| Integration / E2E | `tests/e2e/test_purchase_flow.py` | pytest + httpx against docker-compose stack | `integration` job | real Postgres + RabbitMQ + gateway: register→login→quote→buy→pay→ACTIVE→notification→admin KPIs |
| Frontend build | `frontend` | `tsc --noEmit`, `vite build` | every push | type-safe, buildable bundle |

## Mandatory scenarios
- Premium: each age band, smoker loading only for HEALTH/LIFE, each rider, GST, rounding, out-of-range age / sum / term rejected.
- Auth: register duplicate email → 409; login wrong password → 401 `INVALID_CREDENTIALS`; expired token → 401 `TOKEN_EXPIRED`; refresh rotation + reuse rejected; public register can't become ADMIN.
- RBAC: CLIENT → ADMIN endpoints = 403; CLIENT → other user's policy/payment = 404; ADMIN cannot purchase.
- Payment: idempotent replay returns same payment; wrong owner rejected; non-pending policy rejected; amount always from policy.
- Events: consumers idempotent on duplicate `event_id`.

## Rules for agents
- Never mark tests as skipped/xfail to get green. Never delete a failing test without approval.
- Report the actual command and its tail output as evidence.
- Coverage floor: 80% lines per service (`--cov-fail-under=80`).
