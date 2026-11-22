.PHONY: test-backend api db-migrate db-seed

test-backend:
	cd backend && uv run pytest

api:
	cd backend && uv run uvicorn app.main:app --reload --port $${API_PORT:-8000}

# Load .env (if present) so DB_* settings reach the backend.
LOAD_ENV = set -a; if [ -f .env ]; then . ./.env; fi; set +a;

db-migrate:
	$(LOAD_ENV) cd backend && uv run python -m app.platform.migrate

db-seed:
	$(LOAD_ENV) cd backend && uv run python -m app.platform.seed
