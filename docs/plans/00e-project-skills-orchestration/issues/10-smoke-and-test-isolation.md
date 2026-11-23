# 10: Smoke fixture that can pass, and test isolation

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** M1 milestone review (fix-forward) and recorded leftovers; findings text: `/private/tmp/claude-501/-Users-alexbarba-projects-stock-price-projector-app/2088d093-79d1-4cd4-b2ca-0b898800bb8b/scratchpad/M1-findings.md`

**Scope:** Files: `backend/tests/guards/fixtures/smoke/**`, `backend/tests/guards/test_smoke_fixture.py`, and whichever guards test leaks into the real `.backlog/`.

**Status:** open

- [ ] Finding 4a: ticket 04 of the smoke fixture creates a new table in a new migration instead of adding a column to a non-existing table, and the README says how the clone handles `test_module_generator.py::test_committed_module_matches_generator_output` (e.g. the smoke task updates the generator, or the task lives outside generated modules); the smoke run must be able to pass `make check`
- [ ] Finding 4b: the smoke README checklist covers resume after a stop, silence replacement (simulate), a hard stop (dependency not in spec), the cleanup milestone, the `90-99-close` task (decision log rows, `done`, end-of-spec report), the final re-gate, and the retro
- [ ] Leftover: find the guards test that wrote ticket `01-04` (branch `task/01-04-d`) into the real `<repo>/.backlog/queue/` and isolate it (likely an inherited `GIT_*` env var or a hook resolving the common dir of the outer repo when tests run inside a worktree or under `make check`/the queue gate). Add a guard: a session-scoped autouse fixture in `backend/tests/guards/conftest.py` (or the existing conftest) that fails if the real repo's `.backlog/queue` or `.backlog/parked` gains a file during the test session
- [ ] `make check` green
