# 02: Run state, frontier, outcomes, silence and milestones

**Spec:** docs/specs/00e-project-skills-orchestration.md (Grill Decisions override the body)
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md ("Shared contract for tickets 02–05" is binding)

**What to build:** `scripts/backlog.py`: every command in the plan's `scripts/backlog.py` table, with the run-state layout from the shared contract.

**Blocked by:** 01

**Status:** open

- [ ] Plan parsing reads the approval line, Milestones and Task graph tables exactly as in the 00e plan.md; bad cell, unknown blocker, duplicate ID or cycle → exit 2 naming the problem
- [ ] `approved` checks BACKLOG row (`planned`/`building`), the approval line, and Foundation `done` for non-00x specs; each failed reason in the JSON
- [ ] `init` creates state or resumes (existing states kept, new plan tasks added)
- [ ] `next` respects blockers landed, earliest open milestone, ≤3 in flight / ≤1 ui / ≤1 schema, free slots from `.backlog/slots.json`; `model` opus for complex; lists `held` tasks behind parked/hard-stop/abandoned blockers
- [ ] `mark`, `activity`, `stale` (60 min default; newest branch commit counts as activity)
- [ ] `sync` maps landing.log, queue tickets and parked files to `landed`/`needs-repair`/`parked`
- [ ] `add-task` appends run-time tasks (next free ID, never 99) and copies the ticket
- [ ] `milestone` closed rule (all terminal + gate record after the last landing) and actual-line count with the exclusions; `gate-result` records pass/fail
- [ ] State writes are atomic under flock; works from the main checkout and from a task worktree (state always in the main checkout's `.backlog/`)
- [ ] Table-driven tests in `backend/tests/guards/test_backlog.py` against throwaway repos and fixture plans (subprocess on the real script), including resume after a stop midway
- [ ] stdlib only, Python 3.9 compatible, ruff + pyright clean (as `scripts/merge_queue.py`); exposes small importable helpers (paths, plan parsing, state load/save) for ticket 04

## Notes

Expose `main_checkout()`, `current_checkout()`, `find_plan(spec)`, `parse_plan(path)`, `load_state(spec)`, `save_state(spec, state)` (or equivalent, documented in the module docstring) so `scripts/backlog_report.py` can import them.
