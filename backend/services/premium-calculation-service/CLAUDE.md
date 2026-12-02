# premium-calculation-service — agent notes

- **Responsibility:** Rating engine and quotes — the only place premiums are computed.
- **Port:** 8004 · **Database:** calc_db (this service only)
- **Dependencies:** sync GET catalog-service product
- **Spec (source of truth):** `specs/premium-calculation-service.spec.md` · **Contract:** `contracts/openapi/premium-calculation-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py premium-calculation-service` and update
`frontend/src/shared/api/types.ts`.
