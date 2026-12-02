# SurakshaHub — Instructions for AI coding agents

SurakshaHub is an insurance marketplace (CLIENT + ADMIN) built as 8 FastAPI microservices + API gateway
+ React SPA. You are working inside an **approved architecture**. Your job is to implement specs
faithfully and prove it with tests — not to redesign.

## 1. Before every task
1. Read `docs/context-map.md` and load **only** the files it lists for your task type.
2. For a service change: read `backend/services/<svc>/CLAUDE.md` and `specs/<svc>.spec.md` first.
3. Inspect existing code before editing it. Search before creating (`grep -r`) — do not duplicate.

## 2. Workflow (mandatory)
Understand → Retrieve context → Plan (state files you'll touch) → Implement → Run checks →
Read actual output → Fix → Re-run → Report with evidence.

Checks for a backend service:
```bash
cd backend/services/<svc> && ruff check . && ruff format --check . && mypy app && pytest -q
```
Whole repo: `bash scripts/verify.sh` (what CI runs, minus Snyk/Docker).

## 3. Hard rules (anti-hallucination)
- Never invent endpoints, tables, events, env vars, services or dependencies. If it is not in
  `architecture/skill.md`, `docs/api-contracts.md`, `docs/event-catalog.md`, `docs/database-design.md`
  or the code, it does not exist. Ask.
- A service touches only its own DB. Cross-service data → the approved sync edges or events.
- Never import one service's code from another. Shared code only in `backend/libs/suraksha-common`.
- Money is `Decimal`, computed server-side. Never trust an amount from the client.
- Never hardcode secrets; read from `Settings`. Never write to `.env*` (except `.env.example`).
- Never claim something works without having run it. Never fabricate test output.
- Never skip, xfail or delete tests, or lower thresholds, to get green.
- Never suppress a Snyk/gitleaks finding. Report it.
- Keep frontend types (`frontend/src/shared/api/types.ts`), contracts and specs in sync with backend changes in the same change.
- Mark planned-but-unbuilt items as **Planned**; don't describe them as working.

## 4. Stop and ask a human before
- Adding a service, a sync edge, an event, a dependency, or any technology.
- Changing auth, roles, token TTLs, CORS, rate limits, or anything in `docs/security-guidelines.md`.
- Changing an existing API contract in a breaking way.
- Deleting data, migrations, or files you didn't create.
- Deploying anywhere, especially `production`.

## 5. Map
| Path | What |
|---|---|
| `architecture/skill.md` | approved architecture & rules |
| `backend/skill.md` / `frontend/skill.md` | stack conventions |
| `specs/` | SDD specs — behaviour source of truth |
| `contracts/openapi/` | generated API contracts |
| `docs/` | contracts, DB, security, coding, events, testing, harness, ADRs, open questions |
| `.claude/agents/` | specialised subagents (architect, backend, frontend, verifier, security) |
| `.claude/commands/` | `/spec`, `/implement`, `/verify`, `/security-review` |

## 6. Done means
Spec updated → code → tests (incl. RBAC + error paths) pass → contracts regenerated → lint/type clean →
`docs/verification-status.md` updated with the command you ran. Code that merely exists is not done.
