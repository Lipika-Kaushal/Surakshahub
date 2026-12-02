---
name: surakshahub-backend
description: Conventions for building and changing SurakshaHub FastAPI microservices — layout, shared library, auth dependencies, events, inter-service calls, testing. Use for any work under backend/.
---

# Backend Skill

## Stack
Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 (sync) · PyJWT · bcrypt · httpx · pika · uvicorn.
Do not add packages without approval (`CLAUDE.md` §4).

## Shared library: `backend/libs/suraksha-common` (import name `suraksha_common`)
| Module | Use it for |
|---|---|
| `config.BaseServiceSettings` | subclass per service; validates `JWT_SECRET` ≥ 32 chars |
| `app_factory.create_service_app` | builds the FastAPI app: logging, correlation-ID middleware, error handlers, `/health`, `/ready`, DB init, event consumers |
| `db.Database` | engine/session per service; `get_session` dependency |
| `security` | `create_access_token`, `decode_token`, `mint_service_token`, `get_current_principal`, `get_optional_principal`, `require_roles(Role.ADMIN, ...)`, `Principal` |
| `errors` | `AppError`, `NotFoundError`, `ForbiddenError`, `ConflictError`, `BusinessRuleError` |
| `events` | `EventBus` protocol, `InMemoryEventBus` (tests/local), `RabbitMQEventBus`, `Event` envelope |
| `http.ServiceClient` | outbound calls: timeout, retry (GET only), circuit breaker, service token, correlation-ID propagation; `post_json` = single attempt, returns (status, body) for 2xx/4xx |
| `money.to_money` | Decimal quantisation (2 dp, ROUND_HALF_UP) |
| `logging` | JSON logging + `correlation_id` context var |

Changing this library affects **every** service: run all service test suites (`bash scripts/verify.sh`).

## Writing an endpoint
```python
@router.post("/api/v1/policies", response_model=PolicyOut, status_code=201)
def create_policy(
    body: PolicyCreate,
    principal: Principal = Depends(require_roles(Role.CLIENT)),
    session: Session = Depends(db.get_session),
    svc: PolicyService = Depends(get_policy_service),
) -> PolicyOut:
    return svc.create(session, principal, body)
```
- Router: auth dependency + validation + delegate. Business logic in `service.py`.
- Ownership: `if obj.user_id != principal.user_id and principal.role != Role.ADMIN: raise NotFoundError(...)`.
- Request models: `model_config = ConfigDict(extra="forbid")`, explicit `Field` bounds.
- Response money fields: `Decimal` (serialised as string).

## Events
- Publish **after** commit: `bus.publish("policy.issued", data, correlation_id=...)`.
- Consumers registered in `main.py` via `subscriptions={"payment.completed": handler}`; handler signature `(event: Event, session: Session) -> None`; must be idempotent.

## Outbound calls
Only the sync edges in `architecture/skill.md` §3. Wrap in `clients.py` with a Protocol so tests inject fakes.
Upstream failure → `AppError(503, "UPSTREAM_UNAVAILABLE")`; upstream 404 → map to a domain error.

## Testing
- `conftest.py` builds the app with SQLite in-memory (`StaticPool`), `InMemoryEventBus`, fake clients.
- Tokens in tests via `suraksha_common.testing.token_for(role, user_id)`.
- Each service has `test_contract.py` (provider drift; consumer schema checks where it calls others).
- Commands (from service dir): `ruff check . && ruff format --check . && mypy app && pytest -q --cov=app --cov-fail-under=80`.

## Docker
Build context is `backend/`: `docker build -f services/<svc>/Dockerfile backend/`. Non-root user, slim base,
`HEALTHCHECK` on `/health`, no secrets baked in.
