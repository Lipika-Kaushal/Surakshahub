# admin-service — agent notes

- **Responsibility:** ADMIN-only dashboard KPIs and audit log from events.
- **Port:** 8008 · **Database:** admin_db (this service only)
- **Dependencies:** consumes all events
- **Spec (source of truth):** `specs/admin-service.spec.md` · **Contract:** `contracts/openapi/admin-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py admin-service` and update
`frontend/src/shared/api/types.ts`.
