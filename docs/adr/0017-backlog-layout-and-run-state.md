# 0017. `.backlog/` layout and run state

- **Status:** accepted
- **Date:** 2026-11-22

## Context

A build spans many agents, sleeps and usage limits. Its state must survive a restart, be shared by every task worktree, and stay out of git. The merge queue already keeps `.backlog/queue/`, `parked/`, `landing.log` and `slots.json` ([ADR 0008](0008-merge-queue-ticket-format.md), [ADR 0011](0011-worktree-stacks-and-port-slots.md), [ADR 0012](0012-merge-queue-steps-and-failure-handling.md)). Spec 00e, Grill Decisions 2, 5, 6, 8 and 9.

## Decision

The three scripts (`scripts/backlog.py`, `backlog_check.py`, `backlog_report.py`) find the main checkout as the parent of `git rev-parse --git-common-dir` and keep run state in `<main>/.backlog/<spec-id>/`, git-ignored. They read the plan and spec from the current checkout; exceptions: `backlog_check.py` reads the spec and the stack PRD from `main`, and `backlog_report.py status` without `--json` prints text. Each command prints one JSON object as its last stdout line (except `status` without `--json`); exit 0 ok, 1 refused or check failed, 2 usage or input error.

| Path | Content |
| --- | --- |
| `state.json` | per-task `state`, `slot`, `model`, `started`, `last_activity`, `agent`, `review_round`, `note`; `extra_tasks`; `gates`. Written atomically under `flock` |
| `tasks/<NN>-<slug>.md` | tickets of run-time tasks until the closing task commits them |
| `hard-stops/<NN>-<n>.md` | one question per file; front matter `task`, `kind`, `status` (`open`/`answered`), `answer` |
| `leftovers.jsonl` | `what`, `where`, `why`, `lines`, `schema`, `dependency`, `task`, `time`, `built`; `backlog_report.py mark-built <spec> <n>[,<n>..] --task NN` sets `built` (it refuses a leftover already built by another task and keeps unreadable lines). `leftovers` numbers items `n`, lists `built`, and splits only unbuilt items into `auto` (up to 200 lines, no schema, no dependency) and `owner` |
| `decisions.jsonl` | `date`, `task`, `question`, `options`, `choice`, `reason`, optional `adr` |
| `reviews/<NN>-r<round>.md`, `reports/` | review findings; `M<n>.md` milestone reports and `end-of-spec.md` |

**Task states:** `pending`, `implementing`, `reviewing`, `documenting`, `committed`, `ready`, `landed`, plus `needs-repair`, `parked`, `hard-stop`, `abandoned`. Terminal: `landed`, `parked`, `abandoned`. `sync` reads the queue's files: `landed` and `parked` are facts that override other states; `needs-repair` applies to a `ready` task whose ticket shows a failure.

**Records.** A landing-log entry or parked file counts for a task only when its `branch` is `task/<spec>-<NN>-<slug>`; a stray leaked record is ignored. `milestone` JSON has `range` (`{from, to}` or null), covering only the milestone's own landings before the first landing of a later milestone). `mark` refuses to move a `landed` task to another state. A `hard-stop` marked on a pending task needs no slot and does not count toward W9.

**Frontier.** `next` starts a `pending` task whose blockers are all `landed`, in the earliest milestone not closed, with at most 3 in flight, 1 `ui` and 1 `schema`, within free slots 1 to 3.

**A milestone is closed** when every task is settled and the newest gate record for it is `pass`, made at or after its last landing. Settled means terminal, or held behind at least one parked or abandoned task (those dependents never run); a task held only by a hard stop is not settled. A failing gate keeps it open until fix-forward tasks (`add-task`, same milestone) land and a new record exists.

**Run-time additions** (`add-task`, decisions) stay here until the closing task `<spec>-99-close` (`close`) writes the run-time task rows, their milestones, their tickets (into `issues/`) and the decision-log rows into the plan and sets the row to `done`. `close` refuses unless every task is settled. It writes every leftover not built by a landed task into `reports/end-of-spec.md` and into a `## Leftovers` table in plan.md (`What | Where | Why | Lines | Schema | Dependency`), idempotently, and lists held tasks under `## Held (never started)`. `/build` builds the small ones (up to 200 lines, no schema, no dependency) in a final `cleanup` milestone and marks them built right after `add-task` ([ADR 0013](0013-project-skills-wrap-matt-pocock-skills.md), [ADR 0014](0014-plan-file-format.md)).

## Consequences

- Restart is safe: `init` keeps existing state and adds new plan rows; `sync` re-reads the queue.
- All worktrees see one state, so concurrent writers must use the lock; the scripts do.
- `.backlog/` is local and lost with the clone. Only what `close` commits is in git, including the plan.md `## Leftovers` table; the owner also reads them in the end-of-spec report or with `backlog_report.py leftovers <spec>`.
