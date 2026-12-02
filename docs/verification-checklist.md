# Per-service verification checklist

A service is **complete** only when every box is ticked with evidence (command + result) recorded in
`docs/verification-status.md`. Generated code is not complete code.

| # | Check | How to verify |
|---|---|---|
| 1 | Correct responsibility | Diff only touches what `specs/<svc>.spec.md` describes; `architect` agent review |
| 2 | Independent DB ownership | Own `Base`/models; own `DATABASE_URL`; `check_architecture.py` passes |
| 3 | API contract compliance | `test_contract.py` provider test passes; `export_contracts.py --check` clean; consumer schema tests pass |
| 4 | Authentication & authorization | Every route has `require_roles`/`get_current_principal` or is listed public in the spec; tests for 401, 403, other-owner 404 |
| 5 | Request/response validation | Pydantic `extra="forbid"`, bounds; 422 tests; response models declared |
| 6 | Error handling | Domain errors via `AppError`; tests assert `error.code`; no stack traces in bodies |
| 7 | Logging & monitoring | JSON logs, correlation ID header echoed, state-change INFO logs, no secrets/PII |
| 8 | Unit + integration tests | `pytest` green with coverage ≥ 80%; included in `tests/e2e` flow |
| 9 | Docker build & run | `docker build` succeeds; container runs as non-root; `HEALTHCHECK` passes in compose |
| 10 | Health endpoints | `/health` 200; `/ready` 200 with DB, 503 without |
| 11 | Inter-service communication | Only approved edges; upstream failure → 503 test; events documented + consumers idempotent tests |
| 12 | Security scans | Snyk Open Source/Code/Container high+ clean; gitleaks clean |
