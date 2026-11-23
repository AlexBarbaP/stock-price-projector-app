# Build workflow

How a spec goes from an idea to code on `main` with agents doing the building. You decide what to build and answer the few questions agents may not decide; the rest runs by itself. Background: [ADR 0013](../adr/0013-project-skills-wrap-matt-pocock-skills.md) to [ADR 0017](../adr/0017-backlog-layout-and-run-state.md).

## The commands

Type these in a Claude Code session in the repository root.

| Command | What happens |
| --- | --- |
| `/spec` | Claude interviews you ("grilling"), then writes `docs/specs/NN-name.md`. The spec's row in `docs/BACKLOG.md` becomes `grilled`. |
| `/plan <spec-id>` | After you say "approved", Claude splits the spec into tasks and milestones and writes `docs/plans/<spec-id>-<name>/plan.md` plus one ticket per task. The row becomes `planned`. |
| `/build <spec-id>` | Starts the build and keeps going until every task has landed, been parked or been dropped. It refuses to start unless the row is `planned` or `building`, the plan carries your approval line and, for specs after 00e, the Foundation specs are done. |
| `/milestone <spec-id>` | Runs the full check and a fresh review at the end of a milestone. `/build` calls it for you. |
| `/status [<spec-id>]` | Shows where things are. |

If typing `/status` or `/plan` opens the Claude Code built-in instead of the project skill, ask Claude for "the project status skill" or "the project plan skill". Both are reachable through the Skill tool.

## Approving

After `/spec`, read the spec. Say "approved" in the session when you agree: Claude sets the row to `approved`. After `/plan`, read `plan.md` (the tasks, their order and the milestones) and say "approved" again: Claude writes `Approved by the owner on <date>.` at the top of the plan. `/build` will not start without that line.

Spec and plan files reach `main` through a small docs task and the merge queue, like any other change; you never need to commit them yourself.

## Who does what

Agents are defined in `.claude/agents/`. The orchestrator (the session running `/build`) hands each task to an implementer, then a fresh reviewer, then a doc-writer, then commits and queues it. Complex tasks get the stronger model. A reviewer gets at most 2 rounds; the task becomes a hard stop only if blocking findings remain after round 2. Roles are checked from the code they changed: an implementer that edits ADRs or manual pages, or a reviewer that edits anything, is sent back.

## Hard stops

Some changes agents may not decide alone. The build stops only that task (and tasks that depend on it); independent tasks of the current milestone keep running and landing; later milestones wait, because a stopped task keeps its milestone open.

- A migration that can lose or rewrite data (drop or rename a table or column, change a column type, `UPDATE`, `DELETE`, `TRUNCATE`).
- A new dependency that neither the spec nor the technology-stack PRD names.
- A new network host.
- A question an agent raises itself, such as review findings still open after round 2.

The question appears in the session and in `.backlog/<spec-id>/hard-stops/<task>-<n>.md` (no push or desktop notification). Answer it in the session; Claude records the answer in the decision log and the task continues. A stop you already answered is not raised again.

If the full check at the end of a milestone keeps failing for a flaky or environmental reason (twice, with nothing to fix), that is a milestone-level hard stop: Claude writes the hard-stop file, keyed to the milestone's last landed task, and asks you. No task changes state, because a landed task is never moved back (`backlog.py mark` refuses it). After your answer only the full check is rerun.

## Reading status

`/status` (or `python3 scripts/backlog_report.py status`) shows, per spec: progress per milestone, tasks in flight, parked tasks, open hard stops, leftovers (work found along the way that was not needed for the spec, with a count of those already `built`), and the last full check with its commit and whether that commit is still the tip of `main`. A task is `parked` after it failed the merge queue three times; its worktree is kept (see "Merge queue" in the [README](README.md)).

Milestone reports and the end-of-spec report are in `.backlog/<spec-id>/reports/`. Small leftovers (up to 200 lines, no schema, no dependency) are built by `/build` in a final `cleanup` milestone and counted as `built`; the rest are for you. After the closing task lands they are in the `## Leftovers` table of the spec's `plan.md` (committed). Before that, and also afterwards, find them in the end-of-spec report or with `python3 scripts/backlog_report.py leftovers <spec-id>`, which numbers each item and lists the built ones. Tasks that never started because they sit behind a parked or dropped task are listed under `## Held (never started)` in the end-of-spec report.

## After a stop or sleep

Run `/build <spec-id>` again. It reads the saved state, picks up the queue's results and restarts the agents that were running. While it runs, any agent silent for an hour is stopped and replaced.

## When it is safe to push

Agents never push. Push `main` yourself only after a milestone is closed: all its tasks landed (or parked or dropped), the full check (`make gate`) passed, and `/status` shows that check's commit is the current `main`. After the closing task lands, `/build` runs `make gate` once more and records it, so `/status` shows the check on the final `main`. If `main` has moved since the last passing check, wait for the next milestone or run `make gate` yourself first. Agents run exactly `make gate`, bare (no `cd ... &&`, redirection or wrapper, or it stays sandboxed and fails), and only one run at a time per checkout, because two runs share `.gate/` and the `projector-gate` Compose project.
