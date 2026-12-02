# catalog-service — agent notes

- **Responsibility:** Insurance products (plans): public read, ADMIN CRUD.
- **Port:** 8003 · **Database:** catalog_db (this service only)
- **Dependencies:** none (publishes catalog.plan.changed)
- **Spec (source of truth):** `specs/catalog-service.spec.md` · **Contract:** `contracts/openapi/catalog-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py catalog-service` and update
`frontend/src/shared/api/types.ts`.
