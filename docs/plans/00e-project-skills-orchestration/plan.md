# Plan: 00e Project skills and orchestration

**Spec:** [docs/specs/00e-project-skills-orchestration.md](../../specs/00e-project-skills-orchestration.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-22.

This file is the plan format every later `/plan` writes (Grill Decision 1). `scripts/backlog.py` reads the approval line, the **Task graph** table, the **Milestones** table and the **Decision log** table header; keep their headers exactly as here.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Project skills, agent roles and the backlog helpers, tested, with ADRs | 1900 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | plan-docs | Grill decisions, plan and tickets | — | standard | | | 0 | M1 |
| 02 | backlog-core | Run state, frontier, outcomes, silence and milestones (`scripts/backlog.py`) | 01 | complex | | | 700 | M1 |
| 03 | backlog-check | Hard-stop and role checks on a task diff (`scripts/backlog_check.py`) | 01 | complex | | | 400 | M1 |
| 04 | backlog-report | Leftovers, decisions, status and closing a spec (`scripts/backlog_report.py`) | 02 | standard | | | 400 | M1 |
| 05 | skills-agents | Project skills, agent definitions, local tracker config, CLAUDE.md | 01 | standard | | | 300 | M1 |
| 06 | adrs-manual | ADRs, manual and the smoke-run fixture | 02, 03, 04, 05 | standard | | | 100 | M1 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

## Shared contract for tickets 02–05

All three scripts are stdlib-only Python 3.9 (like `scripts/merge_queue.py`), run as `python3 scripts/<name>.py ...` from any checkout or task worktree. They resolve the **main checkout** as the parent of `git rev-parse --git-common-dir` and keep run state under `<main checkout>/.backlog/<spec-id>/`. They read the plan and spec from the **current checkout** (`git rev-parse --show-toplevel`), so a worktree sees its own plan. `<spec>` is the spec id (`00e`, `01`); the plan folder is the one `docs/plans/<spec-id>-*/` whose name starts with `<spec-id>-`.

Every command prints one JSON object as its last stdout line (human lines before it go to stderr), except `status` without `--json`. Exit codes: 0 ok, 1 refused or check failed (the JSON says why), 2 usage or input error.

### Run state: `.backlog/<spec-id>/`

| Path | Owner | Content |
| --- | --- | --- |
| `state.json` | 02 | `{"spec": id, "tasks": {"<NN>": {"state", "slot", "model", "started", "last_activity", "agent", "review_round", "note"}}, "extra_tasks": [plan-row objects], "gates": [{"milestone", "sha", "result": "pass"/"fail", "time", "report"}]}`; written atomically (temp file + rename) under `flock` on `state.lock` |
| `tasks/<NN>-<slug>.md` | 02 | Ticket text of run-time tasks (fix-forward, cleanup) until the closing task commits them |
| `hard-stops/<NN>-<n>.md` | 03 | One question per file; front matter `task`, `kind` (`destructive-migration`, `dependency`, `host`, `agent`), `status: open/answered`, `answer` |
| `leftovers.jsonl` | 04 | One JSON object per line: `what`, `where`, `why`, `lines`, `schema` (bool), `dependency` (bool), `task`, `time`, and `built` (the task id that built it, set by `mark-built`) |
| `decisions.jsonl` | 04 | `date`, `task`, `question`, `options`, `choice`, `reason`, `adr` (optional) |
| `reports/` | 04 | `M<n>.md` milestone reports, `end-of-spec.md` |

Task states: `pending` → `implementing` → `reviewing` → `documenting` → `committed` → `ready` → `landed`; side states `needs-repair` (queue failure, repairable), `parked` (queue gave up), `hard-stop` (waiting for the owner), `abandoned`. **Terminal:** `landed`, `parked`, `abandoned`. **Settled:** terminal, or `pending` and held behind a parked or abandoned task (it can never start; a hard stop keeps its dependents unsettled because the owner's answer can release them). **In flight** (holds a slot): every non-terminal state except `pending`; a `hard-stop` marked before the task got a slot holds no slot and does not count against W9.

### `scripts/backlog.py` (ticket 02)

| Command | Does |
| --- | --- |
| `approved <spec>` | Exit 0 only if the spec's `docs/BACKLOG.md` row status is `planned` or `building`, `plan.md` has the `Approved by the owner on <date>.` line and, for a spec not in 00a–00e, all of 00a–00e are `done`. JSON lists each failed reason. |
| `init <spec>` | Validate the plan (unknown blocker, a blocker in a later milestone, cycle, bad cell, duplicate ID, reserved ID `00` or `99`, missing `## Decision log` table → exit 2) and create `state.json` with every task `pending`, or keep the existing state (resume) and add tasks new to the plan. Prints the state summary. |
| `next <spec>` | Tasks to start now: `pending`, every blocker `landed`, in the earliest milestone that is not closed, within W9 (≤ 3 in flight, ≤ 1 in-flight `ui`, ≤ 1 in-flight `schema`) and free slots (slots 1–3 minus those used in `.backlog/slots.json`, which also counts parked worktrees). Each item: `id`, `task` (`<spec>-<NN>-<slug>`), `slot`, `model` (`opus` if `complex`, else `sonnet`), `ui`, `schema`. Lowest ID first. Does not change state. Also lists `held` tasks (blocked by a parked, hard-stopped or abandoned task). |
| `mark <spec> <NN> <state> [--slot N] [--agent ID] [--note TEXT]` | Record a transition; sets `started` when entering `implementing`, refreshes `last_activity`; rejects unknown states and any move of a `landed` task (exit 2); entering an in-flight state other than `hard-stop` needs `--slot` when the task has no slot yet. |
| `activity <spec> <NN>` | Refresh `last_activity` to now. |
| `stale <spec> [--minutes 60]` | Tasks with a running agent (`implementing`, `reviewing`, `documenting`, and `needs-repair` when an agent is recorded) whose last activity (the later of `last_activity` and the newest commit time on the task branch) is older than the limit. |
| `sync <spec>` | Read `.backlog/landing.log`, `.backlog/queue/*.json` and `.backlog/parked/*.json` for this spec's task ids (a landing-log entry or parked file counts only when its `branch` is the task's `task/<spec>-<NN>-<slug>`) and update states: `landed` and `parked` (facts: they override any state but `landed` and `abandoned`; a parked task may still become `landed`), `needs-repair` only for a task in state `ready` whose ticket has `failure` and `ready: false` (the post-commit hook drops `failure` on a repair commit and keeps `attempt_count`, so a task in a repair round is never pushed back). Prints the changes. |
| `add-task <spec> --slug S --title T --milestone M [--blocked-by NN,..] [--complexity standard] [--ui] [--schema] [--lines N] [--new-milestone] --ticket FILE` | Append a run-time task (next free ID after the plan's and earlier extra tasks', never 99) to `extra_tasks`, copy the ticket to `tasks/`, state `pending`. The milestone must exist unless `--new-milestone` (e.g. `cleanup`, added after the last); a blocker in a later milestone is refused; `--lines` is not negative. A plan row later added with a run-time task's ID is a duplicate (exit 2). |
| `milestone <spec>` | Current milestone, its tasks and states, `closed` (all its tasks settled, i.e. terminal or held behind a parked or abandoned task (listed as `held`; a hard stop keeps blocking), **and** the newest gate record for it is a pass made after its last landing), and the actual changed lines of its landed commits (`git diff --numstat`, excluding `tests/`, `e2e/`, `*.test.*`, `src/api/generated/`, `openapi.json`, `docs/`), and `range` (`{"from": old_main of its first landing, "to": new_main of its last}`, counting only landings of its own tasks before the first landing of a later milestone, or `null` before any landing) for the milestone-reviewer. |
| `gate-result <spec> --milestone M --sha SHA --pass\|--fail [--report PATH]` | Append a gate record. A failing record leaves the milestone open until the fix-forward tasks (added with `add-task` to the same milestone) land and a new record exists. |

### `scripts/backlog_check.py` (ticket 03)

| Command | Does |
| --- | --- |
| `check <spec> <NN> --role implementer\|doc-writer\|reviewer [--worktree PATH] [--since SHA] [--live]` | Selects one diff in the task worktree (default `.worktrees/<spec>-<NN>`): without `--since`, merge-base(`main`)..`HEAD` (plus uncommitted changes for `reviewer`); with `--since SHA` (any role), `SHA..HEAD` plus uncommitted (staged, unstaged, untracked) changes. `/build` passes the `HEAD` it recorded before the reviewer or doc-writer started: the reviewer must show no diff since it, and the doc-writer's uncommitted docs are checked before the orchestrator commits them. `--live` (any role) adds the uncommitted changes in either mode, so the orchestrator can run `--role implementer --live` to catch files the implementer left uncommitted. Applies the hard-stop rules (Grill Decision 7) and the role path rules (Grill Decision 4) to the selected diff. For each new hard stop writes `.backlog/<spec>/hard-stops/<NN>-<n>.md` (`status: open`; an identical open stop is not written again, an identical answered one is listed under `answered` and does not fail). JSON: `hard_stops` (kind, file, line, detail, stop), `role_violations` (path, rule), `answered`, `new_stops`. Exit 1 if `hard_stops` or `role_violations` is non-empty. Package names are matched case-insensitively against the spec file and `docs/prd/4-technology-stack-prd.md` as on `main` (`_`/`-`/`.` equivalent); a slash list in the text (`numpy/pandas`) names every name, while `@scope/name` does not name bare `name`. |
| `raise <spec> <NN> --question TEXT [--options TEXT]` | An agent-raised hard stop (`kind: agent`). |
| `open <spec>` | Open hard stops (JSON list). |
| `answer <spec> <file> --answer TEXT` | Mark a hard stop answered. |

### `scripts/backlog_report.py` (ticket 04)

| Command | Does |
| --- | --- |
| `leftover <spec> --what --where --why --lines N [--schema] [--dependency] [--task NN]` | Append a leftover. |
| `leftovers <spec>` | Split the leftovers not marked built into `auto` (≤ 200 lines, no schema, no dependency) and `owner`; marked ones are listed under `built`. Each item carries its number `n` (1 = first recorded). |
| `mark-built <spec> <n>[,<n>..] --task NN` | Mark leftovers as built by task NN (the cleanup task made from them, marked when it is added), so a resumed `/build` does not add them again. An unknown number or task, or a leftover already built by another task, is exit 2; lines it cannot parse are kept. |
| `decision <spec> --task NN --question --options --choice --reason [--adr N]` | Append a decision. |
| `status [<spec>] [--json]` | Per spec with state: progress per milestone, in flight, parked, open hard stops, leftovers, the last full gate (milestone, SHA, result) and whether that SHA is the current `main`; leftovers as `{total, auto, owner, built}`; the live status (`building` while any task isn't settled). Without a spec: every spec with a state dir. |
| `report <spec> --milestone M --gate-report PATH --findings FILE` | Write `reports/M.md`: gate summary (copied from `gate-report.md`, including projection timing and the CVE list when present), review findings, the fix-forward tasks added, actual vs estimated lines. |
| `close <spec>` | Run inside the closing task's worktree (`<spec>-99-close`): appends the decision log rows from `decisions.jsonl` to `plan.md`, appends run-time tasks to the task graph and copies their tickets into `issues/`, sets the spec's `docs/BACKLOG.md` row to `done`, writes `reports/end-of-spec.md` (landed, parked or abandoned, held, leftovers for the owner, hard stops, decisions count), and adds the leftovers for the owner to a `## Leftovers` table (`What \| Where \| Why \| Lines \| Schema \| Dependency`, added at the end of `plan.md` when missing). Leftovers for the owner: every leftover not built by a landed task. Refuses (exit 1) while a task is not settled. JSON: `added` (`milestones`, `tasks`, `decisions`, `leftovers`), `tickets`, `report`, `status`, `landed`, `held`, `owner_leftovers`, `hard_stops`, `decisions`. |
| `set-status <spec> <status>` | Set the BACKLOG row status in the current checkout (validated against the status list). |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-22 | plan | How do tracked files change when the orchestrator may not commit on `main`? | Orchestrator edits main checkout; everything through tasks | Everything through tasks | The git guard denies commits on `main`. `/spec` and `/plan` write in a docs task `<spec>-00-docs`, which lands through the queue; run-time additions (fix-forward tasks, cleanup tasks, decisions) live in `.backlog/<spec>/` and the closing task `<spec>-99-close` commits them into `plan.md` and sets `done`. |
| 2026-11-22 | plan | Is `building` committed to `docs/BACKLOG.md`? | Commit it; show it live | Live only | Committing it would need its own task; `status` shows `building` from run state. Committed statuses go `grilled` → `approved` → `planned` (docs task) → `done` (closing task). 00e's own row is set to `building` by ticket 01. |
| 2026-11-22 | plan | Where do per-task agent decisions go? | Ticket file; plan.md directly; `.backlog` then plan.md | `.backlog/<spec>/decisions.jsonl`, written into `plan.md` by `close` | Parallel tasks appending to one committed table would conflict on rebase. |
| 2026-11-22 | plan | One CLI or three scripts? | One `backlog.py`; three scripts | Three scripts sharing state | Tickets 02, 03 and 05 run in parallel without touching the same file; 04 imports 02's helpers. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
