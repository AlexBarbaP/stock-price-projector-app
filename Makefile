.PHONY: test-backend test-frontend api db-migrate db-seed codegen codegen-check

test-backend:
	cd backend && uv run pytest

test-frontend:
	pnpm --dir frontend run test

# Export openapi.json from the backend, then regenerate the TS client from it.
codegen:
	cd backend && uv run python -m app.platform.openapi_export ../openapi.json
	pnpm --dir frontend run codegen

# Fails if codegen changes anything: commit openapi.json and the client first.
codegen-check: codegen
	git diff --exit-code -- openapi.json frontend/src/api/generated
	@git ls-files --others --exclude-standard -- openapi.json frontend/src/api/generated | grep . && { echo "untracked codegen output"; exit 1; } || true

api:
	cd backend && uv run uvicorn app.main:app --reload --port $${API_PORT:-8000}

# Load .env (if present) so DB_* settings reach the backend.
LOAD_ENV = set -a; if [ -f .env ]; then . ./.env; fi; set +a;

db-migrate:
	$(LOAD_ENV) cd backend && uv run python -m app.platform.migrate

db-seed:
	$(LOAD_ENV) cd backend && uv run python -m app.platform.seed
