# Security Guidelines

Changes to anything in this file require human approval (see `CLAUDE.md` → "Stop and ask").

## Authentication
- Passwords: bcrypt (cost 12; tests may lower via `BCRYPT_ROUNDS`). Minimum 8 chars with a letter and a digit.
- Access token: JWT HS256, TTL 15 min, claims `sub` (user id), `role`, `email`, `type="access"`, `iat`, `exp`, `iss="surakshahub-auth"`.
- Refresh token: opaque 256-bit random string; only its SHA-256 hash is stored; TTL 7 days; **rotated** on every refresh; old token revoked. Reuse of a revoked token → 401.
- Service token: JWT with `role="SERVICE"`, `sub=<service-name>`, TTL 5 min, minted by `suraksha_common.security.mint_service_token`.
- `JWT_SECRET` must be ≥ 32 chars; services refuse to start otherwise. Provided by environment / secret manager only.
- Login failures return the same `INVALID_CREDENTIALS` error for unknown email and wrong password.

## Authorization (RBAC)
| Role | Can |
|---|---|
| CLIENT | own profile, own quotes/policies/payments/notifications, public catalogue |
| ADMIN | everything CLIENT-visible for all users, catalogue CRUD, dashboard, audit log; **cannot** buy policies or pay |
| SERVICE | only the GET endpoints listed as sync edges in `architecture/skill.md` |

- Every service enforces roles with `require_roles(...)` dependencies. Gateway checks are defence in depth.
- Ownership: a CLIENT requesting another user's resource gets **404** (don't leak existence).
- Public registration can never create an ADMIN. The first ADMIN is created from `ADMIN_BOOTSTRAP_EMAIL` / `ADMIN_BOOTSTRAP_PASSWORD` if set.
- Frontend route guards are UX only; never a security control.

## Input & output
- All request bodies are Pydantic models with `extra="forbid"`, length limits and numeric bounds.
- SQL only through SQLAlchemy ORM/expressions with bound parameters. No string-built SQL.
- React escapes output by default; `dangerouslySetInnerHTML` is forbidden (ESLint rule).
- Error responses never include stack traces, SQL, tokens or secrets.

## Transport & edge
- Gateway: CORS allow-list from `CORS_ORIGINS`; rate limit (default 120 req/min per IP, 10/min on `/auth/login` and `/auth/register`).
- Security headers added by gateway: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- TLS terminates at the load balancer/ingress in testing/production.

## Secrets
- Never commit secrets. `.env` files are git-ignored; `.env.example` contains placeholders only.
- gitleaks runs in CI and as a pre-commit hook. Claude Code hooks block writes to `.env*` (except `.env.example`) and content that looks like keys.
- Logs must never contain passwords, tokens, or full Authorization headers.

## Scanning policy
- Snyk Open Source, Snyk Code (SAST), Snyk Container, Snyk IaC run in CI; **high/critical findings fail the build**.
- Findings are never suppressed automatically. An ignore needs a `.snyk` entry with reason + expiry and human approval in the PR.
