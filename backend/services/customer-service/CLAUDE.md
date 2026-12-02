# customer-service — agent notes

- **Responsibility:** Customer profiles and nominees.
- **Port:** 8002 · **Database:** customer_db (this service only)
- **Dependencies:** consumes user.registered
- **Spec (source of truth):** `specs/customer-service.spec.md` · **Contract:** `contracts/openapi/customer-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py customer-service` and update
`frontend/src/shared/api/types.ts`.
