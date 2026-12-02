# auth-service — agent notes

- **Responsibility:** Credentials, registration, login, refresh rotation, roles, admin bootstrap.
- **Port:** 8001 · **Database:** auth_db (this service only)
- **Dependencies:** none (publishes user.registered)
- **Spec (source of truth):** `specs/auth-service.spec.md` · **Contract:** `contracts/openapi/auth-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py auth-service` and update
`frontend/src/shared/api/types.ts`.
