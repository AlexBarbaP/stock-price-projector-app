# Smoke fixture

A tiny spec (`docs/specs/90-smoke.md`) and plan (`docs/plans/90-smoke/`) with four trivial tasks: 01 plain, 02 depends on 01, 03 `ui`, 04 `schema` (additive migration only). `backend/tests/guards/test_smoke_fixture.py` checks that `scripts/backlog.py` accepts the plan. The real run below is a supervised manual acceptance (spec 00e, Grill Decision 11), never part of `make check`.

## Supervised smoke `/build`

Use a throwaway clone, never your working checkout: the run creates worktrees, branches and `.backlog/` state.

1. Clone the repo into a scratch folder, `cd` into it, then run `make hooks` and `cp .env.example .env` there.
2. Run it when no other build or gate is running, or change `COMPOSE_PROJECT_NAME` and the ports in the clone's `.env` so the stacks do not clash.
3. Copy the fixture in: `cp -R backend/tests/guards/fixtures/smoke/docs/. docs/`. Add a row for `90` to the second table of `docs/BACKLOG.md` (same 11 columns as the other rows; the Spec cell must start with `[90 `), for example `| 99 | [90 Smoke](specs/90-smoke.md) | — | 00e | supervised | standard | ✓ | ✓ | planned | — | — |`, and set the Foundation specs (00a to 00e) to `done` if they are not. Commit this on a branch and fast-forward `main` with `make merge-ff`, or do it by hand in the clone.
4. Start Claude Code in the clone and run `/build 90`. `python3 scripts/backlog.py approved 90` must pass.
5. Watch for:
   - Tasks 01, 03 and 04 start together (task 02 waits for 01); the `ui` and `schema` tasks never run twice at once.
   - Each task goes implementer, reviewer, doc-writer, commit, `make ready`, `make queue`.
   - No hard stop for task 04 (additive migration). To see one, add `op.drop_column` to its migration and check that a stop file appears in `.backlog/90/hard-stops/` and only task 04 waits.
   - `python3 scripts/backlog.py milestone 90` shows M1 closed after the gate passed; `/milestone 90` writes `.backlog/90/reports/M1.md`.
6. Check `python3 scripts/backlog_report.py status 90`, then delete the clone.
