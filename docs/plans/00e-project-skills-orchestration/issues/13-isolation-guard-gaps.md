# 13: Test-isolation guard gaps and smoke fixture wording

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** cleanup milestone from auto leftovers (`python3 scripts/backlog_report.py leftovers 00e`, items named below)

**Scope:** Files: `backend/tests/guards/conftest.py`, `backend/tests/guards/fixtures/smoke/**`, `backend/tests/guards/test_smoke_fixture.py`.

**Status:** open

- [ ] Leftover 11: the session guard also watches the real `.backlog/landing.log` and `.backlog/slots.json`, and detects overwrites (content hash), not only new files
- [ ] No false failure when a real stale-blocker is parked by a concurrent queue run during a worktree `make check`: only files whose branch does not exist in the repo count (as today for new files); document the rule in the fixture comment
- [ ] Smoke plan row title no longer says nullable column (matches ticket 04 new table); README silence step no longer requires a recent branch commit
- [ ] `make check` green
