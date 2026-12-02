# api-gateway — agent notes

- **Responsibility:** Single entry point: routing, JWT pre-check, rate limiting, CORS, correlation ID. No database.
- **Port:** 8080 · **Database:** none (this service only)
- **Dependencies:** all services (HTTP proxy only)
- **Spec (source of truth):** `specs/api-gateway.spec.md` · **Contract:** `contracts/openapi/api-gateway.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py api-gateway` and update
`frontend/src/shared/api/types.ts`.
