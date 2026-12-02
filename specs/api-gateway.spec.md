# api-gateway — Spec
- **Port:** 8080 · **Implements:** NFR-02, NFR-04 (defence in depth), NFR-07

## Requirements
### GW-01 Routing — Implemented
Forward `/api/v1/<prefix>/...` to the service in `architecture/skill.md` §2, preserving method, path, query, body and these headers: Authorization, Content-Type, Idempotency-Key, X-Correlation-ID. Unknown prefix → 404 `NOT_FOUND`. `assistant` → assistant-service (ADR-0002).
### GW-02 Token pre-validation — Implemented
If Authorization is present it must be a valid, unexpired access token, else 401. `/api/v1/admin/*` requires role ADMIN at the gateway (403 otherwise). Services re-check everything.
### GW-03 Rate limiting — Implemented
In-memory fixed window per client IP: `RATE_LIMIT_PER_MINUTE` (default 120) overall and `AUTH_RATE_LIMIT_PER_MINUTE` (default 10) for /auth/login and /auth/register → 429 `RATE_LIMITED`. (Multi-instance shared limiter **Planned**.)
### GW-04 Correlation & headers — Implemented
Generate X-Correlation-ID if absent; return it; add security headers (nosniff, DENY, no-referrer). CORS from `CORS_ORIGINS`.
### GW-05 Upstream failure — Implemented
Connection error/timeout → 502 `UPSTREAM_UNAVAILABLE`.
