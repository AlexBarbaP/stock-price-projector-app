# 04: Leftovers, decisions, status and closing a spec

**Spec:** docs/specs/00e-project-skills-orchestration.md (Grill Decisions override the body)
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md ("Shared contract for tickets 02–05" is binding)

**What to build:** `scripts/backlog_report.py`: every command in the plan's `scripts/backlog_report.py` table, importing ticket 02's helpers.

**Blocked by:** 02

**Status:** open

- [ ] `leftover` / `leftovers` with the auto-plan split (≤200 lines, no schema, no dependency)
- [ ] `decision` appends to decisions.jsonl
- [ ] `status` (human and `--json`): progress per milestone, in flight, parked, open hard stops (reads hard-stops/ front matter), leftovers, last gate and whether its SHA equals current `main`, live status
- [ ] `report` writes reports/M.md from gate-report.md, a findings file, the fix-forward tasks and actual vs estimated lines
- [ ] `close` appends decisions to plan.md's Decision log, run-time tasks to the Task graph, copies their tickets into issues/, sets the BACKLOG row to `done`, writes reports/end-of-spec.md
- [ ] `set-status` edits only the spec's BACKLOG row status cell; unknown status → exit 2
- [ ] Tests in `backend/tests/guards/test_backlog_report.py` (throwaway repos, fixture plans, real scripts)
- [ ] stdlib only, Python 3.9 compatible, ruff + pyright clean
