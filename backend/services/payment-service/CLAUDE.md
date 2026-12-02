# payment-service — agent notes

- **Responsibility:** Premium payments through a mock gateway with idempotency keys.
- **Port:** 8006 · **Database:** payment_db (this service only)
- **Dependencies:** sync GET policy (policy-service)
- **Spec (source of truth):** `specs/payment-service.spec.md` · **Contract:** `contracts/openapi/payment-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py payment-service` and update
`frontend/src/shared/api/types.ts`.
