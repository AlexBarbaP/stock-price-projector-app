#!/usr/bin/env bash
# make gate: make check (with coverage), then Playwright against a throwaway Compose stack,
# always torn down; writes gate-report.md at the repo root.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
GATE_DIR="$ROOT/.gate"
ENV_FILE="$GATE_DIR/gate.env"
LOGS="$GATE_DIR/logs"
# Overridable so the gate can run beside another stack on the same machine.
WEB_PORT="${GATE_WEB_PORT:-18480}"
API_PORT="${GATE_API_PORT:-18400}"
DB_PORT="${GATE_DB_PORT:-15832}"
PROJECT="${GATE_PROJECT:-projector-gate}"
# Throwaway password, generated per run so no credential literal lives in the repo.
DB_PASSWORD="$(openssl rand -hex 12)"

rm -rf "$GATE_DIR"
mkdir -p "$LOGS" "$GATE_DIR/backups"
cat >"$ENV_FILE" <<ENV
COMPOSE_PROJECT_NAME=$PROJECT
DB_NAME=projector_gate
DB_USER=projector
DB_PASSWORD=$DB_PASSWORD
DB_PORT=$DB_PORT
DB_HOST=127.0.0.1
API_PORT=$API_PORT
WEB_PORT=$WEB_PORT
BACKUP_DIR=$GATE_DIR/backups
ENV

teardown() {
  echo "==> [gate] teardown"
  docker compose --env-file "$ENV_FILE" down -v --remove-orphans >/dev/null 2>&1 || true
}
trap teardown EXIT

record() { printf '%s\t%s\t%s\n' "$1" "$2" "$3" >>"$LOGS/steps.tsv"; }
status=0

# Backend tests run in random order at the gate only: pytest addopts keep pytest-randomly off
# (-p no:randomly) for everyday runs, and a later -p randomly on the command line unblocks it
# (pytest reads -p options in order, addopts first). GATE_TEST_SEED=<n> replays an order.
TEST_SEED="${GATE_TEST_SEED:-$((RANDOM * 32768 + RANDOM))}"
echo "==> [gate] backend test order: random, seed $TEST_SEED"

# 1. make check, tests running with coverage (report only, no threshold)
STEP_LOG_DIR="$LOGS" \
BACKEND_TEST="uv run pytest -p randomly --randomly-seed=$TEST_SEED --cov=app --cov-branch --cov-report=term" \
FRONTEND_TEST="pnpm exec vitest run --coverage --coverage.reporter=text --coverage.reporter=json-summary" \
  bash scripts/check.sh || status=$?

# 2. e2e (only if check passed)
e2e=skipped
if [ "$status" -eq 0 ]; then
  echo "==> [gate] e2e stack up"
  start=$SECONDS
  if make --no-print-directory up ENV_FILE="$ENV_FILE" 2>&1 | tee "$LOGS/stack-up.log" && [ "${PIPESTATUS[0]}" -eq 0 ]; then
    echo "==> [gate] playwright"
    pstart=$SECONDS
    (cd frontend && E2E_BASE_URL="http://127.0.0.1:$WEB_PORT" pnpm exec playwright test) 2>&1 | tee "$LOGS/e2e.log"
    if [ "${PIPESTATUS[0]}" -eq 0 ]; then e2e=pass; else e2e=FAIL; status=1; fi
    record e2e "$e2e" "$((SECONDS - pstart))"
  else
    e2e=FAIL; status=1
    record e2e-stack-up FAIL "$((SECONDS - start))"
    echo "FAIL [gate] step 'e2e-stack-up'" >&2
  fi
else
  echo "FAIL [gate] make check failed; e2e skipped" >&2
fi

# 3. report
sha=$(git rev-parse --short HEAD)
# docs/ is excluded: the owner edits specs and backlog concurrently, which says nothing about
# whether the code under test matches the commit.
dirty=$(git status --porcelain -- . ':!docs' | grep -q . && echo " (+uncommitted changes)" || true)
be_cov=$(grep -E '^TOTAL' "$LOGS/backend-tests.log" 2>/dev/null | awk '{print $NF}')
fe_cov=$(python3 -c "import json;print(json.load(open('frontend/coverage/coverage-summary.json'))['total']['lines']['pct'])" 2>/dev/null)
if grep -q "Using --randomly-seed=$TEST_SEED" "$LOGS/backend-tests.log" 2>/dev/null; then
  order="random, seed $TEST_SEED"
else
  order="random requested, seed $TEST_SEED (not confirmed in the backend test log)"
fi
e2e_summary=$(grep -E '^\s+[0-9]+ (passed|failed|skipped|flaky)' "$LOGS/e2e.log" 2>/dev/null | sed 's/^ *//' | paste -sd, - )
{
  echo "# Gate report"
  echo
  echo "- Time: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "- Commit: $sha$dirty"
  echo "- Result: $([ "$status" -eq 0 ] && echo PASS || echo FAIL)"
  echo
  echo "| Step | Result | Seconds |"
  echo "| --- | --- | --- |"
  while IFS=$'\t' read -r n r s; do echo "| $n | $r | $s |"; done <"$LOGS/steps.tsv"
  echo
  echo "## Backend test order"
  echo
  echo "- Order: $order"
  echo "- Replay: \`cd backend && uv run pytest -p randomly --randomly-seed=$TEST_SEED\` (or \`GATE_TEST_SEED=$TEST_SEED make gate\`)"
  echo
  echo "## Coverage (report only, no threshold)"
  echo
  echo "- Backend coverage (statements + branches): ${be_cov:-n/a}"
  echo "- Frontend line coverage: $([ -n "$fe_cov" ] && echo "$fe_cov%" || echo n/a)"
  echo
  echo "## Playwright"
  echo
  echo "- Result: $e2e${e2e_summary:+ ($e2e_summary)}"
} >"$ROOT/gate-report.md"
echo "==> [gate] wrote gate-report.md"
exit "$status"
