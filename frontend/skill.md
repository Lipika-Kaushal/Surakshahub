---
name: surakshahub-frontend
description: Conventions for the SurakshaHub React SPA (CLIENT + ADMIN modules) — folder rules, API integration, auth/role routing, component and UI standards, testing. Use for any work under frontend/.
---

# Frontend Skill

## Stack (approved)
React 19 · TypeScript 5 (strict) · Vite · React Router 7 · Vitest + Testing Library · ESLint (typescript-eslint).
No UI kits, state libraries, or HTTP libraries — `fetch` via our client only. New deps need approval.

## Folder rules
```
src/
  main.tsx, App.tsx          bootstrapping + route table (the only place routes are declared)
  styles.css                 design tokens + base styles
  shared/                    used by both modules
    api/client.ts            the ONLY place that calls fetch()
    api/endpoints.ts         one typed function per backend endpoint in docs/api-contracts.md
    api/types.ts             TS mirrors of contracts/openapi/*.json response/request models
    auth/AuthContext.tsx     session state, login/logout, token refresh
    auth/RequireRole.tsx     route guard (UX only — backend enforces security)
    components/              Layout, ErrorBanner, Money, etc.
    utils/                   pure helpers (+ *.test.ts)
  client/                    CLIENT module pages/components (role CLIENT + public)
  admin/                     ADMIN module pages/components (role ADMIN)
```
- `client/` and `admin/` **never import each other**. Shared code goes to `shared/`.
- Pages are `XxxPage.tsx` default-exported; components are named exports.

## API integration rules
1. Every request goes through `api()` in `shared/api/client.ts` (adds base URL `VITE_API_BASE_URL`, bearer token, `X-Correlation-ID`, JSON, error parsing, one silent refresh on 401).
2. Add a typed function to `endpoints.ts` for each endpoint you use. **Only endpoints listed in `docs/api-contracts.md`.** Never guess a path or field.
3. Types in `types.ts` must match the OpenAPI schema field-for-field. Money fields are `string` (decimal) — never convert to `number` for arithmetic; display with `formatINR`.
4. Errors surface as `ApiError` (`status`, `code`, `message`, `correlationId`). Show `message` to users; include `correlationId` in the banner for support.
5. Payment requests generate a fresh `Idempotency-Key` per user action (`crypto.randomUUID()`), reused on retry of the same action.

## Auth
- Access token in memory; refresh token in `sessionStorage` (cleared on tab close/logout). Never `localStorage`.
- After login route by role: `ADMIN → /admin`, `CLIENT → /`.
- `<RequireRole roles={["CLIENT"]}>` wraps client-only pages; `<RequireRole roles={["ADMIN"]}>` wraps `/admin/*`.

## UI standards
- Accessible: labelled inputs, buttons not divs, focus visible, color contrast ≥ 4.5:1.
- Loading → `<p aria-busy>`; empty states explicit; errors via `<ErrorBanner>`.
- Never render HTML from data (`dangerouslySetInnerHTML` is lint-banned).
- Currency always via `formatINR` (`en-IN`, ₹).

## Verify
```bash
cd frontend && npm run lint && npm run typecheck && npm run test && npm run build
```
