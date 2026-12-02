# SurakshaHub 🛡️

Insurance marketplace (compare → calculate premium → buy → pay → manage) with **CLIENT** and **ADMIN**
modules, built as **8 FastAPI microservices + API gateway + React SPA**, using spec-driven development,
context engineering and harness engineering for AI-assisted development.

![Architecture](architecture/surakshahub-architecture.png)

## Delivery flow
`requirements → architecture (skill.md) → context engineering → agent design (.claude) → service development → harness engineering → CI/CD + Snyk → production`

| Stage | Where |
|---|---|
| Requirements | `docs/requirements.md`, `docs/open-questions.md` |
| Architecture | `architecture/skill.md`, diagram, `docs/decisions/` |
| Context engineering | `CLAUDE.md`, `docs/context-map.md`, `docs/*.md`, `backend/skill.md`, `frontend/skill.md`, per-service `CLAUDE.md` |
| Agent design | `.claude/` (settings, hooks, subagents, commands) |
| Specs (SDD) | `specs/*.spec.md` → `contracts/openapi/*.json` |
| Services | `backend/services/*`, `frontend/` |
| Harness | `docs/harness-engineering.md`, `scripts/`, `tests/e2e`, `docs/verification-checklist.md` |
| CI/CD + security | `.github/workflows/ci-cd.yml`, `.snyk`, `.gitleaks.toml`, `.pre-commit-config.yaml` |
| Status | `docs/verification-status.md` (what is verified vs. not) |

## Services
| Service | Port | Purpose |
|---|---|---|
| api-gateway | 8080 | entry point, JWT pre-check, rate limit, CORS, routing |
| auth-service | 8001 | register/login/refresh, roles |
| customer-service | 8002 | profiles, nominees |
| catalog-service | 8003 | insurance products (ADMIN CRUD) |
| premium-calculation-service | 8004 | rating engine + quotes |
| policy-service | 8005 | policy lifecycle |
| payment-service | 8006 | mock payment gateway, idempotency |
| notification-service | 8007 | event-driven notifications |
| admin-service | 8008 | ADMIN dashboard + audit log |

## Run locally
```bash
# Full stack (needs Docker)
cp .env.example .env              # set real secrets
make up                           # Postgres + RabbitMQ + 10 services + frontend
open http://localhost:8083        # Docker Compose SPA; API at http://localhost:8082 by default
cd frontend; npm run dev          # Vite development SPA at http://localhost:8081
make e2e

# Without Docker
pip install -r backend/requirements-dev.txt -e backend/libs/suraksha-common
for s in backend/services/*/; do pip install -r $s/requirements.txt; done
(cd frontend && npm ci)
make verify                       # full harness
make smoke                        # all services as processes, sync flows over real HTTP
```
If the default API port is already in use, set `API_PORT` in `.env`; the frontend image uses the same port.
Admin login uses `ADMIN_BOOTSTRAP_EMAIL` / `ADMIN_BOOTSTRAP_PASSWORD` from `.env`.
The local development stack also creates a demo CLIENT account: `demo@surakshahub.example.com` / `DemoUser123`.
These demo credentials are displayed on the login page and are not seeded outside development.
The client journey includes plan search and filtering, quote calculation, a guided application, simulated checkout, and policy management. Policy records link to a 30-page printable specimen for UI demonstration only; it is fictional and not an insurance contract.
Demo payments are simulated; no card data is collected.

### Azure Blob policy-document sync
The assistant can import text-based policy PDFs from the `surakshahub-docs` Azure Blob container into its
document index. In the Azure Portal, open your Storage account → **Security + networking** → **Access keys**
and copy a connection string into `AZURE_STORAGE_CONNECTION_STRING` in the ignored local `.env` file; never
paste this secret into source control or chat.
the example defaults `AZURE_STORAGE_CONTAINER` to `surakshahub-docs`. Recreate the assistant service to load
new environment values (`docker compose -f infra/docker-compose.yml --env-file .env up -d --build assistant-service`).
In Azure Portal, set blob metadata `product_id` to the matching catalog product ID for each policy PDF;
`title` and ISO-8601 `effective_from` are optional. Then sign in as ADMIN, open **Assistant**, and select
**Sync from Azure Blob**. Unmapped PDFs and non-PDF files are reported as skipped. Scanned/image-only PDFs
need OCR before sync; this importer only extracts embedded PDF text. The local app can reach Azure directly,
so deploying the whole project to Azure is not required.
