.PHONY: test-backend api

test-backend:
	cd backend && uv run pytest

api:
	cd backend && uv run uvicorn app.main:app --reload --port $${API_PORT:-8000}
