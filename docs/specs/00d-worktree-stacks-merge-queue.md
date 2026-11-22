---
id: "00d"
title: Worktree stacks and merge queue
depends_on: ["00b", "00c"]
prd_refs: [W5, W6, W7, W9, W10, W19, W25]
modules: [tooling]
---
# 00d — Worktree stacks and merge queue

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

## Problem Statement

`/build` runs up to three tasks at once. Without isolation, parallel agents step on each other's branches, databases and ports. Without a single, automatic way onto `main`, someone has to merge by hand, merge commits appear, and nothing guarantees the fast gate passed on what actually landed. Since nobody reviews code before it reaches `main`, the landing step itself must rebase, regenerate derived files, fix clashing ADR numbers, run the fast gate, and refuse anything that doesn't pass.

## Solution

Two pieces of local machinery, both in the repository and driven by `make`:

1. **Worktree stacks.** A script creates a git worktree and task branch from `main` (only the orchestrator calls it, W5). It gives the worktree its own docker-compose project, named after the worktree, with its own Postgres volume and free ports derived from a slot number (W10). It installs the git hooks (00c). A matching teardown removes the stack, volume and worktree when the task lands or is abandoned.
2. **Merge queue.** One per machine. It takes tickets written by the 00c hook, one at a time, and for each: rebases the task branch onto `main` with rerere off (W6), regenerates derived files (`openapi.json` and the TS client via `make codegen`), renumbers clashing ADRs and refreshes the ADR index, runs `make check` (the fast gate), and fast-forwards `main` (W7). A task that fails gets 2 automatic repair rounds, then is parked with its failure details in `.backlog/` (W19). Tasks that depend on a parked task wait; independent tasks continue.

## User Stories

1. As the orchestrator, I want one command that creates a worktree and task branch from the current `main`, so that every task starts from the latest landed work (W5).
2. As the orchestrator, I want each worktree to get its own compose project, database volume and ports, so that parallel tasks never clash (W10).
3. As the orchestrator, I want ports derived from a slot number, so that three stacks run side by side without me tracking ports by hand.
4. As the orchestrator, I want a slot to be refused when it's already in use, so that two tasks never share a stack.
5. As the orchestrator, I want one command that tears down a worktree's stack, volume and worktree, so that finished or abandoned tasks don't leave containers and disk behind.
6. As an implementer, I want `make up`, `make db-migrate` and the tests to work inside my worktree without extra setup, so that I can start TDD immediately.
7. As an implementer, I want the git hooks already installed in my worktree, so that the guards and the ticket hook (00c) work from the first commit.
8. As the owner, I want tasks to land on `main` only through the merge queue, one at a time, so that nobody merges by hand (W7).
9. As the owner, I want `main` to hold no merge commits, so that history stays linear (W6).
10. As the owner, I want automated rebases to run with rerere off, so that a remembered conflict resolution is never replayed silently.
11. As the merge queue, I want to rebase each task onto the current `main` before checking it, so that the fast gate runs on exactly what will land.
12. As the merge queue, I want to regenerate `openapi.json` and the TS client after the rebase, so that two tasks that both changed the API don't land a stale description.
13. As the merge queue, I want to renumber an ADR whose number clashes with one already on `main` and refresh the ADR index, so that parallel tasks don't break the done check.
14. As the merge queue, I want to run `make check` after regenerating, so that nothing lands without the fast gate passing (Q11).
15. As the merge queue, I want to fast-forward `main` only, so that a non-fast-forward can't happen.
16. As the merge queue, I want a failing task sent back for repair up to 2 times, so that small rebase or gate failures are fixed without the owner.
17. As the merge queue, I want a task still failing after 2 repair rounds parked with its failure details in `.backlog/`, so that it doesn't block the queue (W19).
18. As the orchestrator, I want to know which tasks wait on a parked task, so that I hold them back and keep independent tasks moving.
19. As the owner, I want only one merge queue per machine, so that two queues can never race on `main`.
20. As the owner, I want the queue to recover cleanly after the Mac sleeps or a run stops, so that a half-processed ticket doesn't leave `main` broken.
21. As the owner, I want each landing logged (ticket, commits landed, gate result, time), so that the milestone report and `/status` can show what happened.
22. As the owner, I want parked tasks reported at the end of the spec, so that I decide what to do with them (W19).
23. As the owner, I want every queue guard (no merge commits, fast-forward only, gate required) to have a test proving it bites, so that the queue can't quietly let something through (W25).
24. As the orchestrator, I want the queue to report each outcome (landed, sent back for repair, parked) in a form I can read, so that I can update the task graph.
25. As the owner, I want derived-file regeneration and ADR renumbering to be committed by the queue as part of the task's commits, so that `main` never needs a follow-up fix commit.

## Implementation Decisions

- **Worktree stack interface:** `make task-up TASK=<id> SLOT=<n>` creates the worktree and branch from `main`, writes the worktree's compose project name and ports into its own git-ignored env, installs hooks (`make hooks` from 00c), starts the stack and runs migrations. `make task-down TASK=<id>` stops the stack, removes the volume and the worktree. Slots are 1–3 (the in-flight limit, W9). Ports = base port + slot offset, one block per slot for db, api and web. The orchestrator is the only caller (W5); 00e wraps it.
- **Slot registry:** a small state file in `.backlog/` records which slot holds which task, so a crashed run can be cleaned up and slots are never shared.
- **Merge queue machinery:** local scripts under `tools/` (stack PRD), entry point `make queue`. Input: ticket files written by the 00c hook (format fixed by the shared ADR: task id, spec id, branch, worktree, head SHA, done-check result, timestamp, attempt count).
- **Queue steps per ticket, in order:** take the machine-wide lock → check the ticket's head SHA still matches the branch → rebase onto `main` with rerere off → on conflict: send back for repair → `make codegen` and commit any change → renumber clashing ADRs, update links and the ADR index, commit → `make check` → on pass: fast-forward `main`, remove the ticket, log, call `task-down` → on fail: send back for repair.
- **Repair rounds:** "send back" means the queue records the failure (conflict files or gate output) in the ticket and hands it to the orchestrator, which starts a fresh implementer in the same worktree to fix it. After 2 failed rounds, the ticket moves to `.backlog/parked/` with the failure details, and the worktree is kept for inspection (not torn down).
- **One queue per machine:** a lock file in the main repository's git directory. A second queue refuses to start.
- **Crash safety:** `main` moves only by fast-forward at the very end, so a crash at any earlier step leaves `main` untouched. On start, the queue releases a stale lock (owner process gone) and re-processes the in-flight ticket from the rebase step.
- **The queue runs as the owner's process, outside the agent sandbox,** because it must move `main`, which the 00c hooks deny to agents.
- **Landing log:** one line per outcome in `.backlog/` (append-only), read by `/status` and the milestone report (00e).
- **ADRs:** "Worktree stacks and port slots", "Merge queue steps and failure handling", plus the shared "Merge-queue ticket format" from 00c.

## Testing Decisions

- A good test drives the queue through its public entry point against a throwaway git repository and checks only outcomes: what `main` points to, the commit graph, ticket and parked files, and the log. It doesn't test internal functions.
- **Seam (proposed, confirm in grill):** the `make queue` entry point run against a temporary repository with a stub fast gate (a `make check` that passes or fails on demand) and a stub `codegen`. One seam covers rebase, regeneration, ADR renumbering, fast-forward, repair rounds and parking.
- **Seam (proposed, confirm in grill):** `make task-up` / `make task-down` checked by observable effects: worktree exists, compose project and volume named after it, ports from the slot, nothing left after teardown. Run against real Docker, since it's the thing under test.
- Required "bites" tests (W25): a task that would create a merge commit doesn't land; a task whose gate fails doesn't land; `main` is unchanged after a crash mid-ticket; a second queue refuses to start; ADR clash → renumbered and index updated.
- Prior art: the hook test pattern from 00c and the gate test pattern from 00b.

## Acceptance Criteria

- [ ] `make task-up` creates a worktree, a branch from `main`, its own compose project, volume and slot ports, with hooks installed and migrations run.
- [ ] Three task stacks run side by side without port or volume clashes; a fourth slot is refused.
- [ ] `make task-down` leaves no container, volume or worktree behind.
- [ ] The queue lands a passing ticket by rebase and fast-forward; `main` has no merge commits, and a test proves it.
- [ ] Automated rebases run with rerere off.
- [ ] `openapi.json` and the TS client are regenerated and committed when the rebase changes them.
- [ ] A clashing ADR number is renumbered, its links and the ADR index updated, and the done check passes.
- [ ] A failing ticket is sent back for repair at most 2 times, then parked in `.backlog/parked/` with its failure details; its worktree is kept.
- [ ] Only one queue runs per machine.
- [ ] A crash at any step before fast-forward leaves `main` unchanged, and a restart resumes the in-flight ticket.
- [ ] Every outcome is appended to the landing log.
- [ ] The ADRs listed above are written, and the done check passes.

## Out of Scope

- Writing tickets → 00c (hook).
- Choosing which task to start, starting implementers for repair rounds, holding back dependents of a parked task, and the end-of-spec report → 00e.
- The content of `make check` → 00b.
- CI and pull requests → never (agentic workflow PRD non-goal).

## Open Questions for the Grill

1. **Does the merge queue run as a script called by the orchestrator, or as a long-running local process?** (open in the agentic workflow PRD). Recommendation: **a script the orchestrator calls** (`make queue` processes all waiting tickets, then exits). It's simpler to test, has nothing to supervise, survives the Mac sleeping, and the lock makes concurrent calls safe. A long-running process can be added later if waiting becomes a bottleneck.
2. **Who does repair rounds: the queue or the orchestrator?** Recommendation: the queue only records the failure; the orchestrator starts a fresh implementer (keeps roles clean, W11).
3. **Is a parked task's worktree kept or torn down?** Recommendation: kept until the owner decides, so the failure can be inspected; `/status` lists it.
4. **Base port and slot offset.** Recommendation: slot 0 is the owner's main checkout with the default ports; slots 1–3 add 100 × slot to each port.
5. **Should the queue run the done check again after rebase?** Recommendation: yes, it's part of `make check` (Q11), so no separate step.

## Further Notes

- The fast gate is run on the rebased result, not on the task's original commit, so passing in the worktree isn't enough to land.
- Merge-queue tooling is marked `complex` in the plan (W12: Opus implementer).
