#!/usr/bin/env bash
# make check: run each gate step in order, print its name, stop at the first failure.
# Env: BACKEND_TEST / FRONTEND_TEST override the test commands (make gate adds coverage);
#      STEP_LOG_DIR, when set, receives <step>.log (full output) and steps.tsv (name, status, seconds).
#      CHECK_ROOT, when set, is the tree to check (default: this script's checkout). The merge queue
#      runs main's copy of this file against a task worktree, so a branch cannot weaken its gate.
set -uo pipefail
root="${CHECK_ROOT:-$(dirname "$0")/..}"
cd "$root" || { echo "check: cannot enter $root" >&2; exit 1; }

BACKEND_TEST="${BACKEND_TEST:-uv run pytest}"
FRONTEND_TEST="${FRONTEND_TEST:-pnpm run test}"
CHECK_FAIL_STEP="${CHECK_FAIL_STEP:-}" # test hook: force this step to fail (proves failure naming)

run_step() {
  local name="$1" cmd="$2" start rc log
  echo "==> [check] $name"
  start=$SECONDS
  if [ -n "${CHECK_FAIL_STEP}" ] && [ "$CHECK_FAIL_STEP" = "$name" ]; then
    cmd="echo 'forced failure (CHECK_FAIL_STEP)'; false"
  fi
  if [ -n "${STEP_LOG_DIR:-}" ]; then
    mkdir -p "$STEP_LOG_DIR"
    bash -c "$cmd" 2>&1 | tee "$STEP_LOG_DIR/$name.log"
    rc=${PIPESTATUS[0]}
    printf '%s\t%s\t%s\n' "$name" "$([ "$rc" -eq 0 ] && echo pass || echo FAIL)" "$((SECONDS - start))" >>"$STEP_LOG_DIR/steps.tsv"
  else
    bash -c "$cmd"
    rc=$?
  fi
  if [ "$rc" -ne 0 ]; then
    echo "FAIL [check] step '$name' exited $rc" >&2
    exit "$rc"
  fi
  echo "ok  [check] $name ($((SECONDS - start))s)"
}

[ -n "${STEP_LOG_DIR:-}" ] && rm -f "$STEP_LOG_DIR/steps.tsv"

run_step lint "(cd backend && uv run ruff check . ../.claude/hooks ../scripts && uv run ruff format --check . ../.claude/hooks ../scripts) && pnpm --dir frontend run lint && pnpm --dir frontend run format:check"
run_step typecheck "(cd backend && uv run pyright) && pnpm --dir frontend run typecheck"
run_step backend-tests "cd backend && $BACKEND_TEST"
run_step frontend-tests "cd frontend && $FRONTEND_TEST"
run_step gitleaks "gitleaks git --no-banner --redact"
run_step codegen-check "make --no-print-directory codegen-check"
echo "==> [check] all steps passed"
