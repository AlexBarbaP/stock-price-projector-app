# Smoke fixture

A tiny spec (`docs/specs/90-smoke.md`) and plan (`docs/plans/90-smoke/`) with four trivial tasks: 01 plain, 02 depends on 01, 03 `ui`, 04 `schema` (a `0002` migration that creates one table; additive only). `backend/tests/guards/test_smoke_fixture.py` checks that `scripts/backlog.py` accepts the plan. The real run below is a supervised manual acceptance (spec 00e, Grill Decision 11), never part of `make check`.

## Supervised smoke `/build`

Use a throwaway clone, never your working checkout: the run creates worktrees, branches and `.backlog/` state.

1. Clone the repo into a scratch folder, `cd` into it, then run `make hooks` and `cp .env.example .env` there.
2. Run it when no other build or gate is running, or change `COMPOSE_PROJECT_NAME` and the ports in the clone's `.env` so the stacks do not clash.
3. Copy the fixture in: `cp -R backend/tests/guards/fixtures/smoke/docs/. docs/`. Add a row for `90` to the second table of `docs/BACKLOG.md` (same 11 columns as the other rows; the Spec cell must start with `[90 `), for example `| 99 | [90 Smoke](specs/90-smoke.md) | — | 00e | supervised | standard | ✓ | ✓ | planned | — | — |`, and set the Foundation specs (00a to 00e) to `done` if they are not. Commit this on a branch and fast-forward `main` with `make merge-ff`, or do it by hand in the clone.
   Also in the clone, make `make check` able to pass a second migration: `tree()` in `backend/tests/test_module_generator.py` must skip files under `migrations/versions/` other than `0001_*`, otherwise `test_committed_module_matches_generator_output` fails task 04 and it parks instead of landing. Commit this with the step above.
4. Start Claude Code in the clone and run `/build 90`. `python3 scripts/backlog.py approved 90` must pass.
5. Watch for:
   - Tasks 01, 03 and 04 start together (task 02 waits for 01); the `ui` and `schema` tasks never run twice at once.
   - Each task goes implementer, reviewer, doc-writer, commit, `make ready`, `make queue`.
   - No hard stop for task 04 (additive migration). To see one, add `op.drop_column` to its migration and check that a stop file appears in `.backlog/90/hard-stops/` and only task 04 waits.
   - `python3 scripts/backlog.py milestone 90` shows M1 closed after the gate passed; `/milestone 90` writes `.backlog/90/reports/M1.md`.
6. Resume: while a task is mid-flight (implementer or reviewer running), stop the session, start a new one and run `/build 90` again. It must continue from `.backlog/` (`sync`), start nothing twice, and replace the silent agent only after the stale limit (simulate silence with `python3 scripts/backlog.py stale 90 --minutes 1` after waiting a minute with no agent activity, or by setting the task's `last_activity` in `.backlog/90/state.json` to over an hour ago; `cmd_stale` also counts the newest commit of the task branch not on `main`, so do the second variant before the implementer's first commit or make sure that commit is over an hour old too; the orchestrator must start a replacement implementer).
7. Hard stop: edit task 04's ticket in the clone so it needs a dependency that the spec does not list (or add `op.drop_column`). A stop file must appear in `.backlog/90/hard-stops/`, the terminal must announce the question, only task 04 and its dependents wait, and answering it resumes the task.
8. Leftovers and cleanup: record one small leftover with `python3 scripts/backlog_report.py leftover 90 --what ... --where ... --why ... --lines 5 --task 01`. After M1 passes, `/build` must add a `cleanup` milestone from it, run its task and `/milestone`. Stopping and resuming at this point must not add the milestone twice.
9. Close: the `90-99-close` task runs in `.worktrees/90-99`, lands through the queue, and then `docs/plans/90-smoke/plan.md` holds the decision log rows, the `docs/BACKLOG.md` row for 90 is `done` and `.backlog/90/reports/end-of-spec.md` exists and lists the owner-sized leftovers.
10. Final re-gate and retro: `make gate` passes on the final `main` and `python3 scripts/backlog_report.py status 90` shows the last gate as current `main`; the retro runs inline.
11. Check `python3 scripts/backlog_report.py status 90`, then delete the clone.
