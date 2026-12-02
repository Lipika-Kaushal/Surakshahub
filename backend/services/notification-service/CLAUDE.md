# notification-service — agent notes

- **Responsibility:** Event-driven in-app notifications + mock email log.
- **Port:** 8007 · **Database:** notification_db (this service only)
- **Dependencies:** consumes user.registered, policy.issued/cancelled, payment.*
- **Spec (source of truth):** `specs/notification-service.spec.md` · **Contract:** `contracts/openapi/notification-service.json`

Before editing: read the spec and `backend/skill.md`. Stay inside this folder; changes to
`backend/libs/suraksha-common` affect every service.

Verify (from this folder):
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
If you changed an endpoint: `python ../../../scripts/export_contracts.py notification-service` and update
`frontend/src/shared/api/types.ts`.
