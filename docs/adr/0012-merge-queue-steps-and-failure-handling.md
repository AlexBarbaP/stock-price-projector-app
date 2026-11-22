# 0012. Merge queue steps and failure handling

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Nobody reviews code before it reaches `main`, so the landing step itself must rebase, regenerate derived files, fix clashing ADR numbers, run the fast gate and refuse anything that doesn't pass (W6, W7, Q11). Spec 00d (Grill Decisions 2–4) makes it a script the orchestrator calls, one per machine, that blocks on a failing ticket and parks it after 2 repair rounds (W19). Tickets are the 00c files of [ADR 0008](0008-merge-queue-ticket-format.md).

## Decision

**Entry points.** `make queue` (`scripts/merge_queue.py run`) processes ready tickets and exits; `make queue-status` shows tickets, parked tasks, the blocking ticket and whether a queue runs. Orchestrator only: the git guard denies both to subagents, allows them only in exactly that shape with no variable exported in the same command, and denies running the script directly (rule `merge-queue`). The queue takes no command from its environment: the gate and codegen are fixed (below), so neither a variable nor a copied script with a doctored environment can swap the gate. `make queue-status` is read-only: it never takes the run lock (it reads the holder line and checks the pid), so it can't make a starting queue see `lock_held`.

**One queue per machine.** A non-blocking `flock` on `<git-common-dir>/merge-queue.lock`, held for the whole run; the file records `pid <n> since <time>` while it runs and is emptied on exit. The OS drops the lock when the owner dies, so a stale lock never blocks. A second queue exits at once (`lock_held`).

**Selection and blocking.** A ticket with `attempt_count > 0` blocks the queue. A blocker whose branch or worktree is gone can never be repaired, so the queue parks it (kind `stale-blocker`, with a `reason`, logged) and goes on. If any exists, only the oldest such ticket may be processed, and only once it is `ready` again; until then the run reports `blocked` and lands nothing. Otherwise ready tickets go oldest `timestamp` first, then `task_id`; tickets made ready during a run are picked up in the same run. The blocking marker is `attempt_count`, not `failure`, because the post-commit hook drops `failure` on the repair commit but keeps `attempt_count`.

**Steps per ticket**, in order:

1. Head check: the branch tip equals `head_sha`, the worktree exists and is on the branch; else outcome `stale` (skipped, ticket untouched). A stale blocker keeps the queue blocked.
2. Clean check: uncommitted changes in the worktree are failure kind `dirty`.
3. Write the in-flight marker `.backlog/queue-inflight.json` (task, branch, worktree, pre-rebase head).
4. `git rebase main` in the task worktree with `rerere.enabled=false`. Never a merge commit; a branch whose merges can't be replayed linearly fails as `conflict`.
5. Codegen: `make codegen` in the worktree; any change is committed as `chore(queue): regenerate derived files`.
6. ADR renumbering (below), committed as `docs(queue): renumber ADR 0011 to 0012`; then the index check (below).
7. Re-mark the ticket under the ticket lock: `head_sha` = the final tip, `ready: true`, undoing the `ready: false` the post-rewrite and post-commit hooks wrote for the queue's own rebase and commits.
8. The gate: `main`'s committed `scripts/check.sh`, read with `git show main:scripts/check.sh` into a temp file and run with `bash` in the worktree with `CHECK_ROOT=<worktree>`. A branch that edits its own `check.sh` changes nothing about how it is gated.
9. Record the landing intent in the marker (`landing`: gated SHA, old `main`, attempt count).
10. The branch tip must still equal the gated head; then `make merge-ff BRANCH=<branch> EXPECT=<gated sha>` (fast-forward only to exactly that commit, ADR 0009).
11. Remove the ticket, append the landing log line, `make task-down` (best effort), and remove the marker last.

**Failures.** Each records `failure` in the ticket, sets `ready: false` and increments `attempt_count`. Kinds:

| Kind | Cause | State left behind |
| --- | --- | --- |
| `conflict` | the rebase stopped | `rebase --abort`; branch untouched; conflicted `files` recorded |
| `dirty` | uncommitted changes in the worktree | nothing touched; `files` |
| `codegen` | `make codegen` exited non-zero, or a hook rejected the queue's codegen commit | partial output stashed (`queue: codegen output` in `git stash list`); `stash` (the stash commit SHA), `exit_code`, `output` |
| `renumber` | a hook rejected the renumber commit, or the ADR index after the rebase has a duplicate number or a row linking a missing file | commit case: changes stashed the same way (`stash`); index case: rebased branch kept, `files: ["docs/adr/README.md"]`, the problems in `output` |
| `gate` | the gate failed | rebased branch (and queue commits) kept; `exit_code`, `output` (last 200 lines) |

`failure` is `{kind, at, files?, output?, exit_code?, stash?, reason?}`. Every stash the queue makes is checked (the command's result and the new `refs/stash` subject) and its commit SHA recorded, so the repair (00e: the fresh implementer in that worktree) restores it with `git stash apply <sha>`, independent of stash order. With `attempt_count` ≤ 2 the run stops with `needs-repair` and the queue stays blocked; the orchestrator starts a fresh implementer in the same worktree, which commits a fix and runs `make ready`. When `attempt_count` passes 2 (the initial attempt and 2 repair rounds failed) the ticket moves to `.backlog/parked/<task-id>.json` with its failure, its worktree is kept for inspection, and the queue continues with the next ticket. While parked, a commit in that worktree writes no live ticket (the ticket writer refuses, loudly), so a parked task can't re-enter with a fresh count; the owner either removes the parked file by hand to resume, or abandons the task with `make task-down TASK=<id> FORCE=1` (removes the worktree and the parked file, keeps the branch).

**Queue faults.** A step failing for a reason that is not the ticket's (a git command in a queue step, `main` without `scripts/check.sh`, `make merge-ff` refusing, the branch moving during the gate) is an `error`: the queue restores the worktree (aborts a rebase in progress, stashes anything it left behind as `queue: leftovers of an interrupted queue step`, re-marks the ticket ready if the task's patches are unchanged), clears the marker, counts no attempt, logs `error` and stops the run. A branch that moved during the gate keeps the `ready: false` its new commit wrote, so nothing ungated lands.

**ADR renumbering heuristic.** An ADR is `docs/adr/NNNN-slug.md`. The task's ADRs are files on the rebased branch that `main` lacks. One clashes when `main` has an ADR with the same number that is still on the branch. From the first clashing ADR on (ascending number, then name) the task's ADRs get consecutive numbers above every other ADR (with `main` at 0011, a task's 0011 and 0012 become 0012 and 0013; rewrites are simultaneous, so no chaining). References are rewritten only in lines the task added (`git diff -U0 main HEAD`), because `main`'s clashing ADR landed after the task branched, so the task's text can only mean its own ADR: old file names, `ADR NNNN`/`ADR-NNNN`, `[NNNN]` link text on a line linking the old file, the moved ADR's `# NNNN.` heading, and index rows in `docs/adr/README.md`, re-sorted by number. Limits: bare numbers in prose and references in lines the task didn't add are not rewritten; two task ADRs sharing a number map `ADR NNNN` to the first; an index row is fixed but never created.

**ADR index merges.** `.gitattributes` sets `merge=union` on `docs/adr/README.md`, so two tasks that each append a row don't conflict on rebase (both rows survive; renumbering fixes and sorts them). Side effect: two tasks editing the same row keep both versions. So after renumbering the queue checks the index: two rows with one number, or a row whose link target doesn't exist, fail the ticket as `renumber`; union side effects never land silently. `.gitattributes` is edit-denied to agents (ADR 0009).

**Crash safety.** `main` moves only in `make merge-ff`, so a crash before it leaves `main` unchanged. On start, a leftover in-flight marker means a crash. If it holds a landing intent and `main` already equals the gated SHA, the fast-forward happened: the queue finishes the landing (removes the ticket, writes the landing log line unless it is already there, runs `make task-down`, clears the marker). Otherwise it restores the ticket as for a queue fault: aborts a rebase in progress in that worktree only (never in others, so an implementer's own rebase is safe), stashes the queue's leftovers there (marked `queue: `, so the dirty check never charges the ticket for them), and if the hooks already withdrew readiness restores `ready: true` when `git cherry` shows the branch still holds the pre-rebase patches (ignoring the queue's own `chore(queue): `/`docs(queue): ` commits). The ticket is then processed again from the rebase.

**Landing log.** `.backlog/landing.log`, append-only, one JSON line per outcome (`landed`, `needs-repair`, `parked`, `stale`, `error`) with `time`, `task_id`, `branch`, `attempt_count`; `landed` adds `old_main`, `new_main`, `commits` (the landed SHAs, oldest first), `gate: "pass"` and `teardown` (`ok` or `failed: ...`); failures add `kind`, `worktree_path`, `files`, `stash`; `error` adds `error`. Read by `/status` and the milestone report (00e).

**Output.** `queue: ...` progress lines, then a JSON summary as the last stdout line: `landed` (entries with `task_id`, `branch`, `old_main`, `new_main`, `commits`, `gate`), `needs_repair` and `parked` (entries with `task_id`, `branch`, `worktree_path`, `kind`, `attempt_count`, `files`, `stash`, `output_tail` (last 40 lines), plus `exit_code`/`reason` when present), `stale`, `errors`, `blocked`, `blocked_by` (`null`, or `{task_id, branch, worktree_path, ready, attempt_count}` of the blocking ticket), `lock_held`. 00e's orchestrator reads `needs_repair`/`blocked_by` to start the repair in the right worktree. The script exits 0 (nothing needs repair), 1 (blocked or a ticket needs repair), 2 (error) or 3 (lock held), but `make` turns every non-zero exit into 2, so callers read the JSON, not the exit code.

## Consequences

- Nothing lands without `main`'s gate passing on exactly what lands (`EXPECT`); `main` stays linear, and a crash never leaves it half-moved.
- One failing ticket stops all landing until it is repaired or parked; independent work waits at most two repair rounds.
- The queue's own commits (codegen, renumbering) land as part of the task, so `main` never needs a follow-up fix.
- The renumbering is a heuristic with the limits above; a missed reference is a docs bug, not a broken build.
- Tests: `backend/tests/guards/test_merge_queue.py` drives `make queue` against throwaway repositories with the real `Makefile`, scripts and ticket hooks, a stub `scripts/check.sh` committed on the throwaway `main` and a stub codegen recipe; each guard has a test that bites (no merge commit, gate required and taken from `main`, environment overrides ignored, crash leaves `main` unchanged or finishes the landing, second queue refused, blocking, stale blocker parked, queue faults count no attempt, ADR clash renumbered, broken index refused).
- Known limit: a copy of `merge_queue.py` run under another name escapes the guard (ADR 0009); it can't change the gate the real queue runs.
