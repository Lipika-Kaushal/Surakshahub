# auth-service — Spec
- **Owner DB:** auth_db · **Port:** 8001 · **Prefix:** /api/v1/auth · **Implements:** REQ-C-01, REQ-C-02, REQ-A-01, NFR-03

## Responsibility
Owns credentials and identity: registration, login, token issuance/rotation/revocation, roles. Does NOT store profiles (customer-service).

## Requirements
### AUTH-01 Register — Implemented
Given a new email, When POST /register with valid body, Then 201 with `UserOut` (role `CLIENT`), password stored as bcrypt hash, and `user.registered` published.
Duplicate email (case-insensitive) → 409 `EMAIL_TAKEN`. Weak password (<8, no letter or no digit) → 422. Body containing `role` → 422 (extra forbidden).
### AUTH-02 Login — Implemented
Valid credentials → 200 `TokenPair` {access_token, refresh_token, token_type="bearer", expires_in, user}. Unknown email or wrong password → 401 `INVALID_CREDENTIALS` (same message). Inactive user → 401 `INVALID_CREDENTIALS`.
### AUTH-03 Refresh rotation — Implemented
Valid refresh token → new pair; old refresh token revoked. Reusing a revoked/expired/unknown token → 401 `INVALID_REFRESH_TOKEN`.
### AUTH-04 Logout — Implemented
POST /logout {refresh_token} → 204; token revoked. Unknown token → 204 (no oracle).
### AUTH-05 Me — Implemented
GET /me with valid access token → `UserOut`. Missing token → 401 `UNAUTHENTICATED`; expired → 401 `TOKEN_EXPIRED`.
### AUTH-06 Admin bootstrap — Implemented
On startup, if `ADMIN_BOOTSTRAP_EMAIL` and `ADMIN_BOOTSTRAP_PASSWORD` are set and no user with that email exists, create it with role `ADMIN`.
### AUTH-06 Demo client bootstrap — Implemented
In development only, if `DEMO_BOOTSTRAP_EMAIL` and `DEMO_BOOTSTRAP_PASSWORD` are set and no user with that email exists, create it with role `CLIENT`.
### AUTH-07 List users — Implemented
GET /users (ADMIN) → paginated `UserOut`. CLIENT → 403.

## Events
Publishes `user.registered`. Consumes none.

## Configuration
| Env | Required | Default |
|---|---|---|
| DATABASE_URL | yes | — |
| JWT_SECRET | yes (≥32) | — |
| ACCESS_TOKEN_TTL_MINUTES | no | 15 |
| REFRESH_TOKEN_TTL_DAYS | no | 7 |
| BCRYPT_ROUNDS | no | 12 |
| ADMIN_BOOTSTRAP_EMAIL / ADMIN_BOOTSTRAP_PASSWORD | no | unset |
| DEMO_BOOTSTRAP_EMAIL / DEMO_BOOTSTRAP_PASSWORD | no | unset |
