---
id: "00e"
title: Project skills and orchestration
depends_on: ["00d"]
prd_refs: [W1, W2, W3, W4, W9, W11, W12, W13, W14, W15, W16, W17, W18, W20, R1, R2, R3, R4, Q7, Q8, Q12]
modules: [tooling]
---
# 00e — Project skills and orchestration

> Grilled and approved on 2026-11-22. "Grill Decisions" below override any conflicting line elsewhere in this spec. Status and readiness live in docs/BACKLOG.md.

## Problem Statement

Matt Pocock's skills (`grill-with-docs`, `to-spec`, `to-tickets`, `implement-spec`, `code-review`, `retro`) expect an issue tracker and a PR-based flow. This project has neither: specs and plans are committed files, tasks land through a local merge queue, and the owner wants the whole spec built unattended once it's approved. Nothing yet turns an approved spec and plan into scheduled tasks, role subagents, reviews, milestone gates, hard stops, leftovers and reports. Without that, the owner would have to drive every task by hand, and High autonomy (W1) wouldn't exist.

## Solution

Five thin project skills that wrap Matt Pocock's skills for a local-files workflow, and the `.backlog/` run state they share:

| Command | Wraps | Does |
| --- | --- | --- |
| `/spec` | `grill-with-docs` → `to-spec` | Grills the owner, writes `docs/specs/NN-name.md` with agreed test seams, updates `docs/GLOSSARY.md` and ADRs, marks the spec `grilled` in `docs/BACKLOG.md`. |
| `/plan` | `to-tickets` | Writes `docs/plans/NN-name.md`: task graph, blocking edges, milestones, acceptance criteria, complexity mark per task, empty decision log. |
| `/build` | `implement-spec`, adapted | The orchestrator (Opus) builds the approved spec unattended: schedules the ready frontier under the W9 limits, launches role subagents, feeds the merge queue, handles hard stops and leftovers, runs `/milestone` at each milestone end, and writes the end-of-spec report. |
| `/milestone` | `code-review` (correctness + architecture) + `make gate` | Runs the full gate and a fresh reviewer over the whole milestone diff, writes the milestone report, and turns failures into fix-forward tasks. |
| `/status` | — | Shows progress, parked tasks, leftovers, hard stops, gate results, and whether the last full gate passed on the current `main`. |

`/setup-matt-pocock-skills` is configured with a local-docs tracker, and `CLAUDE.md` holds the standing agent instructions (conventional commits, Q7; glossary terms; no pushing).

## User Stories

1. As the owner, I want `/spec` to grill me before writing a spec, so that no build starts from a spec I haven't thought through (W2).
2. As the owner, I want `/spec` to agree the test seams with me, so that implementers test at the seams I expect.
3. As the owner, I want `/spec` to update the glossary and ADRs as decisions are made, so that the living DDD documents stay current (A15).
4. As the owner, I want `/plan` to write a committed plan with a task graph, blocking edges, milestones, acceptance criteria and a complexity mark per task, so that I can approve exactly what will be built (W3).
5. As the owner, I want `/build` to refuse to start until I have explicitly approved both the spec and the plan, so that nothing unapproved is built.
6. As the owner, I want `/build` to refuse to start a High run before Spec 00 Foundation is done, so that the guardrails exist first (start gate).
7. As the owner, I want `/build` to run the whole spec without me except at hard stops, so that I don't babysit agents (W1).
8. As the orchestrator, I want to pick tasks from the ready frontier (all blockers landed), so that tasks only start when they can succeed.
9. As the orchestrator, I want to respect at most 3 tasks in flight, 1 touching the UI and 1 changing the schema, so that parallel tasks don't collide (W9).
10. As the orchestrator, I want to create each task's worktree and stack through `make task-up`, so that only I create branches (W5).
11. As the orchestrator, I want each stage done by a fresh subagent with only its role's tools, so that roles stay separated (W11).
12. As the owner, I want the reviewer never to edit and the implementer never to write ADRs, so that each role does its own job (W11).
13. As the orchestrator, I want subagents to communicate through pointers (spec, plan, commits), not copied text, so that context stays small and accurate.
14. As the owner, I want implementers on Sonnet by default and on Opus for tasks marked complex, reviewers and the orchestrator on Opus, and explorers and documentation writers on Haiku or Sonnet, so that cost fits the work (W12).
15. As the owner, I want Fable never to be used, so that my model rule is respected (W12).
16. As the orchestrator, I want a subagent silent for 1 hour replaced by a fresh one, so that a hung agent doesn't stall the run (W13).
17. As an implementer, I want to build my task with `/tdd` at the seams the spec agreed, so that tests check behaviour through public interfaces.
18. As the orchestrator, I want each task reviewed by a fresh Opus reviewer running `/code-review` on two axes (Standards, Spec), with at most 2 review-and-fix rounds, so that every task gets an independent review without endless loops (W18, R2, R4).
19. As the reviewer, I want a re-review to block only on an unfixed finding, a regression or an unmet acceptance criterion, so that new nitpicks become leftovers instead of growing the task.
20. As the orchestrator, I want a documentation writer to add or update ADRs and the user manual before the task commits, so that the done check passes.
21. As the owner, I want a destructive migration or a new dependency/external service not named in the stack PRD to pause the whole run, so that I own those decisions (W14).
22. As the owner, I want the hard-stop question written to `.backlog/` and a notification sent to me, so that I see it and can answer in the orchestrator session.
23. As the owner, I want additive migrations already shaped in the spec not to stop the run, so that hard stops stay rare.
24. As the owner, I want every question an agent answers itself written to the plan's decision log (question, options, choice, reason), so that I can skim what was decided (W15).
25. As the owner, I want a decision significant enough for an ADR to also become an ADR, so that architecture decisions are recorded in one place.
26. As the owner, I want work found along the way to become a task only if the spec's acceptance criteria need it, and a leftover otherwise, so that scope stays fixed (W16).
27. As the orchestrator, I want to plan leftovers within the auto-plan limit (about 200 lines, no schema change, no new dependency) into a cleanup milestone at the end of the spec, so that small debts get paid (W17).
28. As the owner, I want larger leftovers listed in the end-of-spec report for me to decide, so that big changes stay my call.
29. As the orchestrator, I want tasks grouped into milestones of about 2,000 changed lines (tests and generated code excluded), so that full gates and reviews happen at a useful size (W20).
30. As the orchestrator, I want to run `/milestone` at each milestone end and start the next milestone only after the full gate passes or its failures land as fix-forward tasks, so that problems don't pile up (W20).
31. As the owner, I want each milestone reviewed by a fresh Opus reviewer who didn't build it, covering correctness and architecture fit (aggregate boundaries, ports, events, glossary terms), so that design drift is caught (R1, Q8).
32. As the owner, I want milestone review findings and gate failures to become fix-forward tasks, never reverts, so that landed work is kept and fixed.
33. As the owner, I want a milestone report showing gate results (including projection timing and the CVE list from `gate-report.md`), the review findings and the fix-forward tasks, so that I know when it's safe to push (R3).
34. As the owner, I want `/status` to show whether the last full gate passed on the current `main`, so that I push only after a passing milestone.
35. As the owner, I want parked tasks held back with their dependents while independent tasks continue, and all of them listed at the end of the spec, so that one failure doesn't stop the run (W19).
36. As the owner, I want `/build` to resume from `.backlog/` run state after a stop (Mac asleep, usage limit), so that a long run isn't lost.
37. As the owner, I want an end-of-spec report and a `retro` with suggested improvements to the environment, so that the workflow gets better spec by spec.
38. As the owner, I want `/build` and `/status` to update the spec's row in `docs/BACKLOG.md` (planned → building → done), so that the backlog stays the single source of status.
39. As an agent, I want `CLAUDE.md` to tell me to write conventional commits, use glossary terms and never push, so that standing rules apply to every session (Q7, Q8, W8).
40. As the owner, I want `/setup-matt-pocock-skills` configured for local files, so that Matt Pocock's skills write to `docs/specs/` and `docs/plans/` instead of an issue tracker.
41. As the owner, I want the project skills to be thin wrappers, so that the plugin version can be pinned or updated with little to change.

## Implementation Decisions

- **Project skills** are committed Claude Code skills, one per command. Each states which Matt Pocock skill it wraps and what it changes: local files instead of a tracker, plan file instead of tickets, merge queue instead of PRs.
- **Spec file:** `docs/specs/NN-name.md`, in the to-spec template, plus front matter (id, title, depends_on, prd_refs, modules), the format already used by the draft specs. Status and readiness live only in `docs/BACKLOG.md`.
- **Plan file:** `docs/plans/NN-name.md`. Sections: milestones (each with its tasks and an estimated line count); tasks (id, title, what it delivers, acceptance criteria, blocked by, complexity `standard`/`complex`, flags `ui` and `schema`); decision log (question, options, choice, reason, date, task). Approval is recorded in the plan (approved by the owner, date).
- **Approval gate:** `/build` checks that the spec's row in `docs/BACKLOG.md` is `approved`, the plan carries the owner's approval, and (for High runs) all Foundation specs are `done`.
- **Orchestrator loop (`/build`):** load the plan and `.backlog/<spec>/state` → compute the ready frontier → start tasks within W9 limits via `make task-up` → per task run implementer → reviewer (up to 2 rounds) → documentation writer → commit (the 00c hook writes the ticket) → call `make queue` → read outcomes (landed / repair / parked) → update state → at milestone boundaries run `/milestone` → at the end plan the cleanup milestone from leftovers, write the report, run `retro`.
- **Role subagents and tools (W11–W12):**

  | Role | Model | Tools |
  | --- | --- | --- |
  | Orchestrator | Opus | All, plus `make task-up/down`, `make queue` |
  | Explorer | Haiku or Sonnet | Read-only |
  | Implementer | Sonnet; Opus if task is `complex` | Read, write in worktree, shell in worktree; no ADR or manual writes |
  | Reviewer | Opus | Read-only, plus running tests |
  | Documentation writer | Haiku or Sonnet | Write only ADRs, manual, glossary |
  | Merger | (the queue script, 00d; an agent only for repair rounds, as an implementer) | — |

  Fable is never set for any role.
- **Silence timeout (W13):** the orchestrator tracks each subagent's last output; after 1 hour it stops it and starts a fresh one on the same task from the last commit.
- **Hard stops (W14):** detected by the orchestrator from the task's diff (a migration that drops, renames or rewrites data, or a backfill; a new entry in a dependency manifest not named in the stack PRD; a new external host) and by agents asking. The run pauses (no new tasks start; in-flight tasks finish but don't enter the queue), the question goes to `.backlog/<spec>/hard-stops/`, and the owner gets a notification. The owner answers in the orchestrator session; the answer goes into the decision log.
- **`.backlog/` layout (gitignored, W4):** `queue/` (tickets, 00c/00d), `parked/` (00d), and per spec: `state` (task status, slots, current milestone), `leftovers`, `hard-stops/`, `reports/` (milestone and end-of-spec reports). Plus the landing log from 00d.
- **Leftovers (W16–W17):** each holds what, where, why, estimated size, schema or dependency flag. At the end of the spec, leftovers within the auto-plan limit become a cleanup milestone; the rest go into the end-of-spec report.
- **Milestones (W20, R1, Q12):** `/milestone` runs `make gate` (00b) on `main`, then a fresh Opus reviewer runs `/code-review` over the milestone diff for correctness and architecture; findings and gate failures become fix-forward tasks in the plan; the report combines `gate-report.md`, findings and the new tasks.
- **`/status`:** reads the plans, `.backlog/` and the landing log; prints progress per milestone, tasks in flight, parked tasks, open hard stops, leftovers, the last full gate result and whether it ran on the current `main`. It also updates `docs/BACKLOG.md` statuses.
- **Notifications to the owner:** a macOS notification for hard stops, parked tasks and end of spec (mechanism confirmed in the grill).
- **`CLAUDE.md`:** conventional commits (Q7), glossary terms (Q8), never push (W8), scope rule (W16), where specs, plans and ADRs live.
- **ADRs:** "Project skills wrap Matt Pocock's skills for local files", "Plan file format", "Orchestrator roles and models", "Hard-stop rules", "`.backlog/` layout".

## Testing Decisions

- Skills are prompts, so they are tested by their observable effects in a tiny fixture project, not by inspecting their wording.
- **Seam (proposed, confirm in grill):** a dry run of `/build` against a fixture spec and plan with 3–4 trivial tasks (one `ui`, one `schema`, one depending on another) in a throwaway repository. Check: tasks start in frontier order, never more than 3 / 1 UI / 1 schema at once, tasks land through the queue, the state file and `docs/BACKLOG.md` update, a milestone triggers `/milestone`, and the run resumes after being stopped midway.
- **Seam (proposed, confirm in grill):** the deterministic helpers (frontier computation under W9 limits, hard-stop detection from a diff, auto-plan-limit check for leftovers, plan file parsing) as plain scripts with table-driven unit tests. These are the parts a machine can check (W25).
- Hard-stop detection gets "bites" tests: a dropping migration, a new dependency and a new host each pause the run; an additive migration doesn't.
- Lean checks: no tests on prompt wording or on the reviewers' judgement.
- Prior art: 00c hook tests and 00d queue tests (throwaway repositories, stubs for the gate).

## Acceptance Criteria

- [ ] `/spec`, `/plan`, `/build`, `/milestone` and `/status` exist as committed project skills, each naming the Matt Pocock skill it wraps.
- [ ] `/setup-matt-pocock-skills` is configured with a local-docs tracker.
- [ ] `/build` refuses an unapproved spec or plan, and refuses High runs before Foundation is done.
- [ ] A fixture dry run respects the frontier and the W9 limits, and lands every task through the merge queue.
- [ ] Role subagents run with the tools and models in the table; no role uses Fable.
- [ ] A silent subagent is replaced after 1 hour.
- [ ] A destructive migration, an unlisted dependency or an unlisted host pauses the run, writes the question to `.backlog/`, and notifies the owner; an additive migration doesn't.
- [ ] Agent-answered questions appear in the plan's decision log.
- [ ] Leftovers within the auto-plan limit become a cleanup milestone; larger ones appear in the end-of-spec report.
- [ ] `/milestone` runs `make gate` and a fresh reviewer, writes a report, and creates fix-forward tasks for failures and findings.
- [ ] `/status` shows progress, parked tasks, hard stops, leftovers, and whether the last full gate passed on the current `main`.
- [ ] `/build` resumes from `.backlog/` state after a stop.
- [ ] `docs/BACKLOG.md` statuses are updated by `/build` and `/status`.
- [ ] `CLAUDE.md` holds the conventional-commit, glossary, no-push and scope rules.
- [ ] The end of a spec produces an end-of-spec report and a `retro`.
- [ ] The ADRs listed above are written, and the done check passes.

## Out of Scope

- Hooks and the merge-queue ticket → 00c.
- Worktree stacks and the merge queue itself → 00d.
- The gates inside `make check` and `make gate` → 00b.
- Low and Medium autonomy, PRs, CI, an issue tracker, remote agents → never (agentic workflow PRD non-goals).

## Open Questions for the Grill

1. **How is the owner notified of a hard stop?** Recommendation: a macOS notification (via `osascript` or Claude Code's push notification) plus the question file in `.backlog/`; nothing leaves the machine.
2. **Do in-flight tasks finish during a hard stop?** Recommendation: they finish their current stage but don't enter the queue until the owner answers, so nothing lands while a decision is open.
3. **How are changed lines counted for milestone size?** Recommendation: estimated per task in the plan; the actual count (diff of non-test, non-generated files) is reported per milestone, and a milestone closes when its planned tasks land, not at an exact count.
4. **Where does the decision log live: inside the plan or beside it?** Recommendation: a section at the end of the plan file, since W4 says "plans with their decision logs".
5. **Should `/spec` also mark the BACKLOG row `grilled`, and the owner's approval be recorded by a command?** Recommendation: yes, `/spec` sets `grilled`; the owner says "approved" and the agent records it in both the plan and `docs/BACKLOG.md`.
6. **Pin the Matt Pocock plugin version now?** Recommendation: pin it once Foundation is done, so High runs don't break on an update.

## Grill Decisions

Grilled on 2026-11-22. These override conflicting lines above (including the plan path `docs/plans/NN-name.md`, the macOS notification, "pauses the whole run" and the done check).

1. **Plan layout.** A plan is a folder `docs/plans/<spec-id>-<name>/`: tickets stay in `issues/NN-slug.md` (the to-tickets local format used by 00a–00d), plus `plan.md` holding the owner's approval line, the milestones, the task-graph table (id, title, blocked by, complexity, ui, schema, estimated lines, ticket link) and the decision log (question, options, choice, reason, date, task). The table is machine-read; its format is fixed in the 00e `plan.md` and an ADR.
2. **Helpers in protected `scripts/`.** The deterministic parts live in stdlib Python 3.9 scripts under the edit-protected `scripts/`: `scripts/backlog.py` (plan parsing, run state, frontier, outcomes, silence, milestones, status, leftovers, decisions, BACKLOG updates) and `scripts/backlog_check.py` (hard-stop and role checks on a task diff). They are called directly with `python3` (no make target). Tests live in `backend/tests/guards/` (throwaway repos, fixture plans), like the 00d queue tests.
3. **Engine: Agent tool in the orchestrator session.** `/build` launches background subagents with the Agent tool, as `implement-spec` does, and asks `scripts/backlog.py` for every scheduling decision. No Workflow script.
4. **Roles.** Committed agent definitions in `.claude/agents/` (explorer, implementer, reviewer, doc-writer, milestone-reviewer) carry each role's tools and default model; never Fable. The orchestrator passes `model: opus` to the implementer for `complex` tasks. `scripts/backlog_check.py` enforces role path rules from the diff: an implementer diff touching `docs/adr/` or `docs/manual/` is sent back; a doc-writer diff outside `docs/adr/`, `docs/manual/`, `docs/GLOSSARY.md`, `docs/context-map.md` is sent back; a reviewer must leave no diff.
5. **Notifications: file + terminal only.** A hard stop, a parked task and the end of a spec are written to `.backlog/<spec>/` (hard stops to `hard-stops/NN.md`) and announced in the orchestrator session. No push or macOS notification (`osascript` is blocked by the sandbox).
6. **Hard stops hold only the stopped task.** The stopped task (and every task that depends on it) waits for the owner's answer and never enters the queue; independent tasks keep running and landing. The answer goes into the decision log.
7. **Hard-stop detection (diff of the task branch against `main`).** Destructive migration: a migration file adding `op.drop_table`, `op.drop_column`, `op.rename_table`, `alter_column(... new_column_name=...)`, or `op.execute` with `UPDATE`, `DELETE`, `TRUNCATE` or `ALTER ... TYPE` (rewrite or backfill). Dependency: a new entry in a `pyproject.toml` dependency list or a `package.json` dependency map whose package name appears neither in the spec nor in `docs/prd/4-technology-stack-prd.md`. Host: a new host in `network_allowlist` of `.claude/hooks/guard-config.json`, or a new `http(s)://` host in source that is not on that allowlist (localhost, `example.*` and `*.test`/`*.invalid` ignored). Agents can also raise a hard stop themselves. Additive migrations pass.
8. **Milestones by plan estimate.** `/plan` estimates lines per task and groups tasks into milestones of about 2,000 lines. A milestone closes when all its tasks have landed or are parked; `/milestone` reports the actual count (`git diff --numstat`, tests, generated code and docs excluded) for comparison only.
9. **Silence (W13).** `backlog.py` records each running subagent's start and last activity (newest commit in its worktree, or an `activity` call). The orchestrator re-checks at least every 20 minutes (a long wakeup fallback) and `backlog.py stale` lists anything silent for 60 minutes; the orchestrator stops it and starts a fresh one from the last commit.
10. **Approval.** `/spec` sets the BACKLOG row to `grilled`. When the owner says "approved" the agent sets `approved`, then `planned` once `/plan` has written the plan, and writes `Approved by the owner on <date>.` in `plan.md`. `/build` refuses unless the row is `planned` or `building`, the plan has that line, and (for any spec outside 00a–00e) all Foundation specs are `done`.
11. **Test seams.** Seam 1: the `scripts/backlog.py` and `scripts/backlog_check.py` command lines, driven against throwaway repositories and fixture plans with table-driven tests (frontier and W9 limits, parked and hard-stopped dependents, every hard-stop rule biting and an additive migration passing, role path rules, the leftover auto-plan limit, resume from state, status and BACKLOG updates). Seam 2: one supervised smoke `/build` of a tiny fixture spec as manual acceptance, not automated. No tests on prompt wording.
12. **No plugin pin.** The project skills follow the Matt Pocock plugin as it updates; they name what they wrap so a breaking update is easy to locate.
13. **No done check.** 00b dropped it. The documentation writer still runs per task before the commit; the queue's gate is `make check`.
14. **00e is built by dogfooding 00d:** one task stack per ticket via `make task-up`, implementer and reviewer subagents, `make ready`, `make queue`.

## Further Notes

- Foundation (00a–00e) is built under supervision (W26); this spec is the last piece before the start gate.
- Orchestrator tooling is marked `complex` (W12: Opus implementer).
