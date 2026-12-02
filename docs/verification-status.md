# Verification Status

Only results that were actually executed are recorded here, with the command used.
**Last run:** 2026-12-01 (initial build), local workspace, Python 3.13 / Node 22.

## Executed and passing
| Check | Command | Result |
|---|---|---|
| Full local harness (48 checks) | `bash scripts/verify.sh` | **ALL CHECKS PASSED** (33 s) |
| Architecture guardrails | `python scripts/check_architecture.py` | passed, 9 services; negative test confirmed it flags an unapproved edge + undocumented event |
| Contract drift | `python scripts/export_contracts.py --check` | 9 contracts up to date |
| Agent hooks | `python scripts/test_hooks.py` | 10/10 cases block/allow as specified |
| Backend tests (unit + API + contract + RBAC) | `pytest` per package | 110 passed — common 10, gateway 17, auth 17, customer 6, catalog 6, calc 24, policy 13, payment 9, notification 4, admin 4; every service ≥ 95% line coverage (floor 80%), common lib 78% (floor 75%, RabbitMQ adapter left to e2e) |
| Static analysis / types | `ruff check`, `ruff format --check`, `mypy app` per package | clean |
| Frontend | `npm run lint && npm run typecheck && npm run test && npm run build` | clean; 11 tests passed; production bundle built |
| Multi-process smoke (real HTTP between services) | `python scripts/smoke_local.py` | 15/15 checks passed: gateway routing + JWT, calc→catalog, policy→calc/catalog, payment→policy with service tokens, idempotent payment, RBAC, admin bootstrap |
| Compose file | `docker compose -f infra/docker-compose.yml config --quiet` | valid |

### 2026-12-02 — assistant-service added (ADR-0002), Windows workspace, Python 3.14 / Node
| Check | Command | Result |
|---|---|---|
| Backend harness, all 10 services + common lib | `bash scripts/verify.sh backend` | ruff, format, mypy, pytest **PASS** for every package. The first 3 rows reported FAIL only because `python3` isn't on PATH on Windows; they were run directly below |
| Architecture guardrails | `python scripts/check_architecture.py` | passed, 10 services (new edges + `anthropic` dep allow-listed per ADR-0002) |
| Contract drift | `python scripts/export_contracts.py --check` | 10 contracts up to date (new `assistant-service.json`) |
| Agent hooks | `python scripts/test_hooks.py` | all cases ok |
| assistant-service tests | `pytest` | 47 passed, 98.5% coverage; LLM, embeddings provider and upstreams are fakes (no network) |
| suraksha-common (new `ServiceClient.post_json`) / api-gateway (new `assistant` route) | `pytest` | 12 passed / 18 passed |
| Frontend (assistant pages) | `npm run lint && npm run typecheck && npm run test && npm run build` | clean; 24 tests passed; bundle built |
| assistant-service extractive relevance filter + price detection | `ruff check . && ruff format --check . && mypy app && pytest` | clean; 57 passed, 98.7% coverage |
| RAG pipeline live, no Docker (10 processes via `scripts/run_local.py`, SQLite, in-memory events) | `python scripts/seed_assistant_docs.py` | 4 sample wordings indexed (23/12/15/15 clauses); through the gateway: coverage questions ANSWERED with the right clause first, unrelated question NOT_IN_DOCUMENTS, price question without details NEEDS_DETAILS, price question with details QUOTED by premium-calculation-service |

## NOT yet verified (do not claim these work)
| Item | Why not run | How to verify |
|---|---|---|
| assistant-service against the real Claude API | No `ANTHROPIC_API_KEY` used; adapter tested with a fake SDK client | Set `LLM_PROVIDER=anthropic` + key, upload a wording, ask questions; review answer quality on real documents |
| Voyage AI embeddings against the real API | No key; tested with a mock transport | `EMBEDDING_PROVIDER=voyage`, then `POST /api/v1/assistant/documents/reindex`; re-tune `RETRIEVAL_MIN_SCORE` |
| Retrieval quality on real 30-page wordings | Only small fixture documents tested | Build an eval set of real questions → expected clauses |
| assistant-service Docker image / compose / Postgres | Same limits as the rows below | `docker build -f backend/services/assistant-service/Dockerfile backend`, `make up` |
| Docker image builds + container runtime | Workspace couldn't pull base images (registry blocked) | `images` CI job or `docker build -f backend/services/<svc>/Dockerfile backend` |
| Cross-service events over RabbitMQ (policy activation, notifications, admin KPIs, profile-from-event) | No broker available locally; unit tests cover handlers via in-memory bus only | `make up && make e2e` or CI `integration` job |
| PostgreSQL behaviour (types, constraints) | Unit tests use SQLite | CI `integration` job |
| Snyk (Open Source, Code, Container, IaC), gitleaks | Needs `SNYK_TOKEN` / CI | CI `security` + `images` jobs |
| GitHub Actions workflow execution | Not pushed to GitHub yet | First PR run |
| Deployment | No hosting target approved (open question Q4) | — |
