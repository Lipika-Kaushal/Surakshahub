# API Contracts

> Human-readable contract. The **machine-readable source of truth** is `contracts/openapi/<service>.json`,
> exported from code by `scripts/export_contracts.py` and checked in CI (provider drift test + consumer
> schema validation). If this file and the OpenAPI file disagree, the OpenAPI file wins and this file
> must be fixed in the same PR.

## Conventions
- Base path: `/api/v1`. JSON only (`application/json`). snake_case fields.
- Auth: `Authorization: Bearer <access_token>`. Roles: `CLIENT`, `ADMIN`, `SERVICE`.
- IDs: UUID v4 strings. Timestamps: ISO-8601 UTC. Money: decimal **string** with 2 dp (e.g. `"12980.00"`), INR.
- Correlation: clients may send `X-Correlation-ID`; gateway generates one otherwise; echoed in every response.
- Pagination: `?limit=` (1–100, default 50) `&offset=` (default 0). List responses: `{"items": [...], "total": n}`.
- Error body (all services):
```json
{"error": {"code": "QUOTE_EXPIRED", "message": "Quote has expired", "details": null, "correlation_id": "..."}}
```
| HTTP | When | Example codes |
|---|---|---|
| 400 | business rule violated | `QUOTE_EXPIRED`, `AGE_OUT_OF_RANGE`, `IDEMPOTENCY_KEY_REQUIRED` |
| 413 | body > 1 MiB (gateway) | `PAYLOAD_TOO_LARGE` |
| 401 | missing/invalid/expired token | `UNAUTHENTICATED`, `TOKEN_EXPIRED` |
| 403 | authenticated but wrong role/owner | `FORBIDDEN` |
| 404 | resource not found (or not visible to caller) | `NOT_FOUND` |
| 409 | conflict / duplicate | `EMAIL_TAKEN`, `INVALID_STATE`, `ALREADY_PAID`, `QUOTE_ALREADY_USED` |
| 422 | request validation failed | `VALIDATION_ERROR` |
| 429 | gateway rate limit | `RATE_LIMITED` |
| 502/503 | upstream unavailable | `UPSTREAM_UNAVAILABLE`, `ASSISTANT_UNAVAILABLE`, `ASSISTANT_BUSY` |

## Endpoint index
Legend: **P** public · **C** CLIENT · **A** ADMIN · **S** SERVICE

### auth-service
| Method | Path | Roles | Notes |
|---|---|---|---|
| POST | /api/v1/auth/register | P | → 201 `UserOut`; emits `user.registered` |
| POST | /api/v1/auth/login | P | → `TokenPair` |
| POST | /api/v1/auth/refresh | P | rotates refresh token |
| POST | /api/v1/auth/logout | P | revokes refresh token → 204 |
| GET | /api/v1/auth/me | C,A | current user |
| GET | /api/v1/auth/users | A | paginated users |

### customer-service
| GET | /api/v1/customers/me | C | auto-creates empty profile if missing |
|---|---|---|---|
| PUT | /api/v1/customers/me | C | update profile |
| GET | /api/v1/customers/me/nominees | C | |
| POST | /api/v1/customers/me/nominees | C | share_percent total ≤ 100 |
| DELETE | /api/v1/customers/me/nominees/{id} | C | |
| GET | /api/v1/customers | A | paginated |

### catalog-service
| GET | /api/v1/catalog/products | P | active only; `?category=`; ADMIN sees inactive with `?include_inactive=true` |
|---|---|---|---|
| GET | /api/v1/catalog/products/{id} | P,S | |
| POST | /api/v1/catalog/products | A | emits `catalog.plan.changed` |
| PUT | /api/v1/catalog/products/{id} | A | emits `catalog.plan.changed` |
| DELETE | /api/v1/catalog/products/{id} | A | soft delete (`is_active=false`) |

### premium-calculation-service
| POST | /api/v1/quotes | P,C | anonymous allowed; stores `user_id` if authenticated |
|---|---|---|---|
| GET | /api/v1/quotes/{id} | C(owner),A,S | |

### policy-service
| POST | /api/v1/policies | C | body `{quote_id}`; → 201 `PENDING_PAYMENT` |
|---|---|---|---|
| GET | /api/v1/policies/mine | C | |
| GET | /api/v1/policies/{id} | C(owner),A,S | |
| POST | /api/v1/policies/{id}/cancel | C(owner),A | |
| GET | /api/v1/policies | A | `?status=` |

### payment-service
| POST | /api/v1/payments | C | header `Idempotency-Key` (8–64 chars) required |
|---|---|---|---|
| GET | /api/v1/payments/mine | C | |
| GET | /api/v1/payments | A | |

### notification-service
| GET | /api/v1/notifications/mine | C,A | |
|---|---|---|---|
| POST | /api/v1/notifications/{id}/read | C,A (owner) | |

### admin-service
| GET | /api/v1/admin/dashboard | A | KPIs from event read model |
|---|---|---|---|
| GET | /api/v1/admin/audit-events | A | `?event_type=` |

### assistant-service (ADR-0002)
| POST | /api/v1/assistant/ask | C,A | `{question, product_ids? \| policy_id?}` → `AskOut` (status, cited parts, quote from calc, disclaimer) |
|---|---|---|---|
| POST | /api/v1/assistant/documents | A | new policy-document version → 201 `DocumentOut` |
| GET | /api/v1/assistant/documents | A | `?product_id=` versions |
| GET | /api/v1/assistant/documents/{id}/clauses | A | clauses of a version |
| POST | /api/v1/assistant/documents/reindex | A | re-embed all clauses |
| POST | /api/v1/assistant/consistency-check | A | website text vs policy document |

### All services
`GET /health` (liveness, no deps) · `GET /ready` (DB reachable). Not exposed through the gateway.

> Note: FastAPI documents 422 with its default `HTTPValidationError` schema in the OpenAPI files;
> the actual body is the standard error envelope above (`code = VALIDATION_ERROR`, `details` = list of `{loc,msg,type}`).

## Contract change process
1. Update the spec (`specs/<service>.spec.md`).
2. Change code + tests.
3. Run `python scripts/export_contracts.py` and commit the regenerated JSON.
4. Update consumers (frontend `src/shared/api/types.ts`, calling services) in the same PR.
5. Breaking change → new version path + ADR.
