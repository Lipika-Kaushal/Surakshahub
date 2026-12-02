# Coding Standards

## Repository layout
```
CLAUDE.md                     global agent instructions (read first)
.claude/                      agents, commands, hooks, settings
architecture/skill.md         approved architecture
backend/skill.md              backend conventions
backend/libs/suraksha-common  the ONLY shared backend code
backend/services/<svc>/       one folder per service (see below)
frontend/skill.md             frontend conventions
frontend/src/{client,admin,shared}
specs/<svc>.spec.md           SDD specs (behaviour source of truth)
contracts/openapi/<svc>.json  generated API contracts
docs/                         cross-cutting standards + ADRs
infra/                        docker-compose, db init
scripts/                      verification tooling
```

### Service layout
```
backend/services/<svc>/
  CLAUDE.md          service-local agent notes (scope, deps, gotchas)
  pyproject.toml     deps + tool config
  Dockerfile
  app/
    main.py          create_app() wiring only
    config.py        Settings(BaseServiceSettings)
    models.py        SQLAlchemy models (this service's DB only)
    schemas.py       Pydantic request/response models
    service.py       business logic (no FastAPI imports)
    api.py           routers (thin: validate → call service → map)
    consumers.py     event handlers (if any)
    clients.py       outbound HTTP clients (if any)
  tests/
    conftest.py
    test_*.py        unit/API tests (SQLite, in-memory bus, fake clients)
    test_contract.py provider contract drift test
```

## Naming
| Thing | Convention | Example |
|---|---|---|
| Service folder | kebab-case + `-service` | `policy-service` |
| Python modules/functions | snake_case | `calculate_premium` |
| Classes / Pydantic models | PascalCase; `XxxIn`, `XxxOut`, `XxxUpdate` | `QuoteOut` |
| DB tables | snake_case plural | `refresh_tokens` |
| Events | `<aggregate>.<past-tense-verb>` | `payment.completed` |
| Error codes | UPPER_SNAKE | `QUOTE_EXPIRED` |
| Env vars | UPPER_SNAKE | `JWT_SECRET` |
| React components | PascalCase file + export | `PolicyCard.tsx` |
| Hooks | `useXxx` | `useAuth` |

## Python
- Python 3.12, type hints everywhere, `mypy` clean (strict-optional). `ruff` lint + format (line length 100).
- Money: `Decimal` only; quantise with `suraksha_common.money.to_money`.
- No business logic in routers. No `print`; use `logging.getLogger(__name__)`.
- Raise `AppError(status, code, message)` (or subclasses) for expected failures; let unexpected errors become 500 via the shared handler.
- Time: `datetime.now(UTC)`; store UTC.

## Error handling & logging
- Shared handlers in `suraksha_common.errors` produce the error body defined in `docs/api-contracts.md`.
- JSON logs: `timestamp, level, service, logger, message, correlation_id` + extras. One log line per request (method, path, status, duration_ms).
- Log at INFO for state changes (policy issued), WARNING for rejected business operations, ERROR for unexpected failures. Never log secrets/PII beyond user_id.

## TypeScript / React — see `frontend/skill.md`.

## Git
- Conventional commits (`feat(policy-service): ...`). One service per PR where possible.
- PR must link the spec section it implements and include test evidence (CI run).
