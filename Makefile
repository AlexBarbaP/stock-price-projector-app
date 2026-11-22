.PHONY: check gate merge-ff task-up task-down task-list task-clean queue queue-status lint typecheck hooks ready test-backend test-frontend api db-migrate db-seed codegen codegen-check up down dev db-backup db-restore

# Env file for Compose and the db targets. Override: make up ENV_FILE=/path/to/file
ENV_FILE ?= .env
COMPOSE = docker compose --env-file $(ENV_FILE)

test-backend:
	cd backend && uv run pytest

test-frontend:
	pnpm --dir frontend run test

# Fast gate for every task: lint, types, all tests, gitleaks, codegen no-diff. Stops at the first failing step and names it.
# Needs no .env and no running stack (tests use testcontainers, so Docker must be running).
check:
	@scripts/check.sh

# Full gate: make check with coverage, then Playwright against a throwaway Compose project (torn down after); writes gate-report.md.
gate:
	@scripts/gate.sh

# Fast-forward main to BRANCH's tip; refuses non-fast-forwards (and, with EXPECT=<sha>, a tip other than that SHA).
# The only allowed way to move main.
# BRANCH and EXPECT reach the script through the environment, not the recipe text.
merge-ff:
	@scripts/merge-ff.sh

# Task stacks (spec 00d): a worktree in .worktrees/<spec-id>-<NN>/ on branch task/<TASK> from main,
# with its own env file (compose project, volume, ports = default + 100 x SLOT). Starts no stack.
# TASK, SLOT and FORCE reach the script through the environment, not the recipe text.
task-up:
	@python3 scripts/task_stack.py up

# Stop the task's stack (if running), remove its volume, worktree and slot; keeps the branch.
# Refuses uncommitted changes or a parked ticket unless FORCE=1 (on a parked task, FORCE=1 abandons
# it: the parked record is removed too).
task-down:
	@python3 scripts/task_stack.py down

# Show which task holds which slot.
task-list:
	@python3 scripts/task_stack.py list

# Drop slot entries whose worktree no longer exists (after a crash).
task-clean:
	@python3 scripts/task_stack.py clean

# Merge queue (spec 00d): land ready tickets one at a time (rebase onto main with rerere off,
# gate, make merge-ff EXPECT=<gated sha>, remove ticket, landing log, task-down). One per machine;
# a failed ticket blocks the queue until it lands or is parked. Last stdout line: JSON summary.
# The gate is always main's scripts/check.sh run against the worktree; no variable changes it.
# Exit 1 blocked, 2 error, 3 lock held.
queue:
	@python3 scripts/merge_queue.py run

# Show tickets, parked tasks, the blocking ticket and whether a queue is running.
queue-status:
	@python3 scripts/merge_queue.py status

# Lint and format checks (no writes): ruff (backend, guard hooks, scripts), ESLint, Prettier.
lint:
	cd backend && uv run ruff check . ../.claude/hooks ../scripts
	cd backend && uv run ruff format --check . ../.claude/hooks ../scripts
	pnpm --dir frontend run lint
	pnpm --dir frontend run format:check

# Strict types: pyright (backend, guard hooks and scripts as Python 3.9) and tsc (frontend).
typecheck:
	cd backend && uv run pyright
	pnpm --dir frontend run typecheck

# Install the git pre-commit, post-commit and post-rewrite hooks (ruff, Prettier, gitleaks; merge-queue ticket, refreshed after rebase/amend). Hooks live in the common .git/hooks, so linked worktrees share them. Needs gitleaks: brew install gitleaks
hooks:
	@command -v gitleaks >/dev/null || { echo "gitleaks not found: brew install gitleaks"; exit 1; }
	cd backend && uv run pre-commit install --config ../.pre-commit-config.yaml

# Mark this task branch's merge-queue ticket ready; only valid when the ticket's head is the current HEAD (commit first).
ready:
	@python3 scripts/queue_ticket.py ready

# Export openapi.json from the backend, then regenerate the TS client from it.
codegen:
	cd backend && uv run python -m app.platform.openapi_export ../openapi.json
	pnpm --dir frontend run codegen

# Fails if codegen changes anything: commit openapi.json and the client first.
codegen-check: codegen
	git diff --exit-code -- openapi.json frontend/src/api/generated
	@git ls-files --others --exclude-standard -- openapi.json frontend/src/api/generated | grep . && { echo "untracked codegen output"; exit 1; } || true

api:
	$(LOAD_ENV) cd backend && uv run uvicorn app.main:app --no-access-log --reload --port $${API_PORT:-8000}

# Load $(ENV_FILE) (if present) so DB_* settings reach the backend.
LOAD_ENV = set -a; if [ -f "$(abspath $(ENV_FILE))" ]; then . "$(abspath $(ENV_FILE))"; fi; set +a;

db-migrate:
	$(LOAD_ENV) cd backend && uv run python -m app.platform.migrate

db-seed:
	$(LOAD_ENV) cd backend && uv run python -m app.platform.seed

# Start db, api and web in Compose (build, wait for healthy). Creates .env from .env.example if missing.
up:
	@if [ ! -f $(ENV_FILE) ]; then cp .env.example $(ENV_FILE); echo "Created $(ENV_FILE) from .env.example; review it."; fi
	$(COMPOSE) up -d --build --wait

# Stop the stack; the database volume is kept.
down:
	$(COMPOSE) down

# Hot reload: db in Compose, api (uvicorn --reload) and Vite on the host. Ctrl-C stops both.
dev:
	@if [ ! -f $(ENV_FILE) ]; then cp .env.example $(ENV_FILE); echo "Created $(ENV_FILE) from .env.example; review it."; fi
	$(COMPOSE) up -d --wait db
	@set -e; set -a; . "$(abspath $(ENV_FILE))"; set +a; \
	( cd backend && uv run python -m app.platform.migrate ); \
	( cd backend && exec uv run uvicorn app.main:app --no-access-log --reload --port $$API_PORT ) & api=$$!; \
	trap 'kill $$api 2>/dev/null || true' EXIT INT TERM; \
	pnpm --dir frontend run dev --host 127.0.0.1

# Compressed (pg_dump -Fc) dump of the database to $BACKUP_DIR/<db>-<UTC timestamp>.dump.
db-backup:
	@set -e; set -a; . "$(abspath $(ENV_FILE))"; set +a; \
	[ -n "$$BACKUP_DIR" ] || { echo "BACKUP_DIR is not set in $(ENV_FILE)"; exit 1; }; \
	mkdir -p "$$BACKUP_DIR"; \
	file="$$BACKUP_DIR/$$DB_NAME-$$(date -u +%Y%m%dT%H%M%SZ).dump"; \
	$(COMPOSE) exec -T db pg_dump -Fc -U "$$DB_USER" -d "$$DB_NAME" > "$$file.tmp"; \
	mv "$$file.tmp" "$$file"; echo "Wrote $$file"

# Restore a dump (FILE=...) into the running db; replaces existing objects.
db-restore:
	@set -e; [ -n "$(FILE)" ] || { echo "Usage: make db-restore FILE=path/to/dump"; exit 1; }; \
	[ -f "$(FILE)" ] || { echo "No such file: $(FILE)"; exit 1; }; \
	set -a; . "$(abspath $(ENV_FILE))"; set +a; \
	$(COMPOSE) exec -T db pg_restore --clean --if-exists --no-owner -U "$$DB_USER" -d "$$DB_NAME" < "$(FILE)"; \
	echo "Restored $(FILE)"
