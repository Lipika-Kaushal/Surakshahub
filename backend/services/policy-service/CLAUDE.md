# policy-service — agent notes

- **Responsibility:** Purchased policy lifecycle PENDING_PAYMENT → ACTIVE → CANCELLED.
- **Port:** 8005 · **Database:** policy_db (this service only)
- **Dependencies:** sync GET quote (calc) + product (catalog); consumes payment.*
- **Spec (source of truth):** `specs/policy-service.spec.md` · **Contract:** `contracts/openapi/policy-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py policy-service` and update
`frontend/src/shared/api/types.ts`.
