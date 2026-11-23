# 15: Gate report not polluted by nested check.sh runs

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** cleanup milestone, leftover 21 (`python3 scripts/backlog_report.py leftovers 00e`)

**Scope:** Files: `backend/tests/guards/` only (tests that spawn `scripts/check.sh` or `scripts/gate.sh` with an inherited environment). `scripts/**` is protected; if the fix truly needs a script change, stop and report it instead of editing.

**Status:** open

Background: `make gate` (`scripts/gate.sh`) runs `scripts/check.sh` with `STEP_LOG_DIR=.gate/logs`, `BACKEND_TEST=... --cov ...` and `FRONTEND_TEST=...`. During that run, `backend/tests/guards/test_check_script.py` spawns `check.sh` with `env={**os.environ, ...}`, so the nested run inherits `STEP_LOG_DIR`: it deletes the gate's `steps.tsv` (`check.sh` line 38) and appends a forced `lint FAIL` row. The gate report on `b563306` showed `lint | FAIL`, no typecheck row and `Backend coverage: n/a`, although every step passed.

- [ ] Test first (`mattpocock-skills:tdd`): a test that fails while `STEP_LOG_DIR` (pointing at a temp dir holding a sentinel `steps.tsv`) is set in the test process env, proving the nested run leaves it untouched
- [ ] Strip `STEP_LOG_DIR`, `BACKEND_TEST` and `FRONTEND_TEST` from the env every guards test passes to `check.sh`/`gate.sh` (one small helper is fine); check the other guards tests that spawn these scripts with `os.environ`
- [ ] Find out why the backend coverage figure was n/a (`gate.sh` greps `^TOTAL` in `.gate/logs/backend-tests.log`). If the nested run caused it (log overwritten via `tee`), the same fix covers it; say so in your report with evidence. If the cause lies in `scripts/gate.sh`, do not edit it: report it
- [ ] `make check` green
