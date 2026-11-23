# Plan: 00e Project skills and orchestration

**Spec:** [docs/specs/00e-project-skills-orchestration.md](../../specs/00e-project-skills-orchestration.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-22.

This file is the plan format every later `/plan` writes (Grill Decision 1). `scripts/backlog.py` reads the approval line, the **Task graph** table, the **Milestones** table and the **Decision log** table header; keep their headers exactly as here.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Project skills, agent roles and the backlog helpers, tested, with ADRs | 1900 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | plan-docs | Grill decisions, plan and tickets | — | standard | | | 0 | M1 |
| 02 | backlog-core | Run state, frontier, outcomes, silence and milestones (`scripts/backlog.py`) | 01 | complex | | | 700 | M1 |
| 03 | backlog-check | Hard-stop and role checks on a task diff (`scripts/backlog_check.py`) | 01 | complex | | | 400 | M1 |
| 04 | backlog-report | Leftovers, decisions, status and closing a spec (`scripts/backlog_report.py`) | 02 | standard | | | 400 | M1 |
| 05 | skills-agents | Project skills, agent definitions, local tracker config, CLAUDE.md | 01 | standard | | | 300 | M1 |
| 06 | adrs-manual | ADRs, manual and the smoke-run fixture | 02, 03, 04, 05 | standard | | | 100 | M1 |
| 07 | skill-flow-fixes | Skill flow fixes from the M1 review | — | standard |  |  | 60 | M1 |
| 08 | backlog-state-fixes | backlog.py and backlog_report.py fixes from the M1 review | — | complex |  |  | 150 | M1 |
| 09 | backlog-check-fixes | backlog_check.py fixes | — | standard |  |  | 60 | M1 |
| 10 | smoke-and-test-isolation | Smoke fixture that can pass, and test isolation | — | standard |  |  | 60 | M1 |
| 11 | milestone-stop-and-range | Milestone-level gate stop and milestone range | — | standard |  |  | 40 | cleanup |
| 12 | diff-submodule-pin | Pin the batched diff format | — | standard |  |  | 15 | cleanup |
| 13 | isolation-guard-gaps | Test-isolation guard gaps and smoke wording | — | standard |  |  | 30 | cleanup |
| 14 | skill-name-shadowing | Project skills vs built-in status and plan | — | standard |  |  | 20 | cleanup |
| 15 | gate-report-isolation | Gate report not polluted by nested check.sh runs | — | standard |  |  | 20 | cleanup |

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
| 2026-11-22 | 03 | How do reviewer and doc-writer checks see only their own changes? | check diffs vs merge-base; --since <sha>; orchestrator checks by hand | --since <sha>: <sha>..HEAD plus uncommitted | Against the merge-base the implementer's commits always trip the reviewer and doc-writer rules |
| 2026-11-22 | 02 | Does a failing gate record close a milestone? | any gate record; newest record must pass | newest record for the milestone must be pass, at or after its last landing | A lone fail must not close the milestone before fix-forward tasks exist; /milestone re-runs after they land |
| 2026-11-22 | 05 | Round-2 re-review found one mechanical regression (worktree paths); hard stop or fix? | hard stop for owner; one more fix verified by orchestrator | fix by implementer, verified by orchestrator with grep | Path rename with no judgement involved; a hard stop would cost owner time for nothing |
| 2026-11-22 | 06 | Start 06 before its blocker 04 landed? | wait; start in parallel | start in parallel, rebase onto main before its fix round | 06 documents the contract, not 04's internals; saves a serial step |
| 2026-11-22 | 07 | Separate cleanup milestone for the auto leftovers, or fold them into M1 fix-forward tasks touching the same files? | cleanup milestone after M1; fold into fix-forward | fold into M1 fix-forward tasks 07-10 | Same files as the review fixes; one gate and one review instead of two |
| 2026-11-22 | 08 | make gate fails twice on e2e-stack-up (Docker TLS through the sandbox proxy); what now? | keep retrying; hard stop for the owner | hard stop: owner runs make gate outside the sandbox | Environmental, not code; every check step passes; the sandbox can't be changed by agents |
| 2026-11-23 | 08 | Hard stop 08-1: does the M1 gate pass outside the sandbox? | pass; fail | pass | Owner ran make gate on 34534e5 outside the sandbox: PASS |
| 2026-11-23 | 11 | Milestone-level gate stop: add a task-less form to backlog_check.py raise? | task-less raise; key the stop file to the milestone's last landed task | key to last landed task | Ticket scope covers backlog.py only; mark now refuses landed tasks, so the stop no longer moves state |
| 2026-11-23 | 14 | Are project skills status and plan reachable despite built-in /status and /plan? | keep names + fallback line; rename | keep names + fallback line | The Skill tool lists both project skills by name; no evidence they are unreachable |
| 2026-11-23 | 15 | Fix the polluted gate report inside 00e or leave it as a leftover? | task in cleanup \| leftover | task in cleanup | The cleanup milestone gate must be recorded from an accurate report; the fix is a small test-isolation change in backend/tests/guards |
| 2026-11-23 | 15 | Where does the env-stripping helper live? | test file \| guards conftest autouse | test file | An autouse fixture would strip the variables the regression test sets itself, so the test could not be proven red |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Edit denies on scripts/**, Makefile, hooks are root-anchored and did not stop edits under .worktrees/<id>/ (implementers edited scripts/ there; the queue lands them) | .claude/settings.json permissions, write_guard | Protected paths are effectively editable through task worktrees; owner decision since settings are protected | 30 |  | ✓ |
| Submodule-pin test is not red/green: use diff.submodule=diff with an unchecked-out gitlink before and a checked-out submodule (2 changed files) after the migration; code comment should blame 'diff', not 'log'; terse --live help | backend/tests/guards/test_backlog_check.py:272, scripts/backlog_check.py:199 | Review 12-r1 (non-blocking) | 30 |  |  |
| milestone_range drops late fix-forward landings of a reopened milestone (after a later milestone started); return late landings separately; make the order parameter required | scripts/backlog.py milestone_range | Review 11-r1 (non-blocking) | 25 |  |  |
| build/SKILL.md says 'keyed to a landed task'; use milestone/SKILL.md wording ('the milestone's last landed task', 'rerun only the gate') | .claude/skills/build/SKILL.md Hard stops | Review 14-r1 (non-blocking) | 2 |  |  |
| Isolation guard still flags a stale-blocker the queue parks (branch gone) as parked ticket and landing.log line; rare false failure during a concurrent worktree make check | backend/tests/guards/backlog_isolation.py | Review 13-r2 (non-blocking) | 15 |  |  |
| Reopened milestone after a parked task lands late: review range omits it while actual_lines counts it | scripts/backlog.py milestone_range | Cleanup milestone review (leftover) | 20 |  |  |
| After a milestone-level stop, resume reruns /milestone and a second failing gate raises a duplicate stop file; check backlog_check.py open first | .claude/skills/milestone/SKILL.md, build/SKILL.md | Cleanup milestone review (leftover) | 5 |  |  |
| ADR 0017 line 25 unbalanced parenthesis | docs/adr/0017-backlog-layout-and-run-state.md | Cleanup milestone review (leftover) | 1 |  |  |
| Smoke fixture task 04 slug still nullable-column while title says new table | backend/tests/guards/fixtures/smoke | Cleanup milestone review (leftover) | 5 |  |  |
| gate.sh takes no lock on .gate or the projector-gate Compose project; two make gate runs in one checkout delete each other's logs (coverage n/a, duplicated steps.tsv rows, e2e FAIL) | scripts/gate.sh | Review 15-r1; protected script, owner edit | 15 |  | ✓ |
| test_nested_run test sets BACKEND_TEST/FRONTEND_TEST but the forced lint fail exits first, so only STEP_LOG_DIR stripping is proven | backend/tests/guards/test_check_script.py | Review 15-r1 (non-blocking) | 5 |  |  |
| milestone and build skills don't say to run make gate bare and one at a time (only ADR 0009 and manual do) | .claude/skills/milestone/SKILL.md:11, .claude/skills/build/SKILL.md:46 | Cleanup milestone review 2 (leftover) | 2 |  |  |
| clean_env does not strip CHECK_ROOT/CHECK_FAIL_STEP; nested check.sh not fully isolated | backend/tests/guards/test_check_script.py | Cleanup milestone review 2 (nit) | 2 |  |  |
