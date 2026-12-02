.PHONY: verify verify-backend verify-frontend contracts arch smoke up down e2e

verify:            ## full local harness (what CI runs before Snyk/Docker)
	bash scripts/verify.sh
verify-backend:
	bash scripts/verify.sh backend
verify-frontend:
	bash scripts/verify.sh frontend
contracts:         ## regenerate contracts/openapi/*.json after an API change
	python scripts/export_contracts.py
arch:
	python scripts/check_architecture.py
smoke:             ## broker-less multi-process smoke test (sync paths only)
	python scripts/smoke_local.py
up:
	docker compose -f infra/docker-compose.yml --env-file .env up -d --build --wait
down:
	docker compose -f infra/docker-compose.yml down
e2e:
	set -a; . ./.env; set +a; E2E_BASE_URL=http://localhost:8080 pytest tests/e2e -q
