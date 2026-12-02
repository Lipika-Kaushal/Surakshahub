# Context Map — what to read for which task

Goal: load **only** relevant context. Source-of-truth precedence when documents disagree:

1. Running code + its tests (what *is*)
2. `contracts/openapi/*.json` (API shape)
3. `specs/<service>.spec.md` (intended behaviour)
4. `architecture/skill.md` + accepted ADRs in `docs/decisions/` (structure)
5. `docs/*.md` standards
6. Everything else (READMEs, comments)

If 1 disagrees with 2–4, treat it as a **bug or undocumented change**: report it, do not silently "fix" either side.

| Task | Read first | Read if needed |
|---|---|---|
| Any task | `CLAUDE.md` | `docs/verification-status.md` |
| Change one backend service | `backend/services/<svc>/CLAUDE.md`, `specs/<svc>.spec.md`, `backend/skill.md` | `docs/api-contracts.md` (that service's section), `docs/database-design.md` (that DB) |
| Add/change an endpoint | spec + `docs/api-contracts.md` + `contracts/openapi/<svc>.json` | consumers: grep `frontend/src/shared/api` and other services' `clients.py` |
| Add/change an event | `docs/event-catalog.md` | every consumer's `consumers.py` |
| Touch `suraksha-common` | `backend/skill.md` §shared lib | **all** services importing the changed symbol (`grep -r symbol backend/services`) — run every service's tests |
| Frontend work | `frontend/skill.md`, `frontend/src/shared/api/types.ts` | relevant spec for the endpoint |
| Auth / roles / secrets | `docs/security-guidelines.md` | auth-service spec — **ask before changing** |
| CI, scanning, Docker | `docs/harness-engineering.md` | `.github/workflows/ci.yml` |
| New service / new sync edge / new tech | `architecture/skill.md` | **stop: needs ADR + approval** |

## Do not load by default
Other services' code, `contracts/openapi/*.json` of unrelated services, `frontend/` for backend-only tasks,
`architecture/*.svg|png`, lock files.

## Keeping context fresh
- Behaviour change → update the spec in the same PR.
- Endpoint change → regenerate contracts (`python scripts/export_contracts.py`).
- Architecture change → ADR + update `architecture/skill.md` + regenerate diagram.
- Verification state → update `docs/verification-status.md` only with evidence (command + result).
