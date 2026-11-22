# 0012. Merge queue steps and failure handling

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Nobody reviews code before it reaches `main`, so the landing step itself must rebase, regenerate derived files, fix clashing ADR numbers, run the fast gate and refuse anything that doesn't pass (W6, W7, Q11). Spec 00d (Grill Decisions 2–4) makes it a script the orchestrator calls, one per machine, that blocks on a failing ticket and parks it after 2 repair rounds (W19). Tickets are the 00c files of [ADR 0008](0008-merge-queue-ticket-format.md).

## Decision

**Entry points.** `make queue` (`scripts/merge_queue.py run`) processes ready tickets and exits; `make queue-status` shows tickets, parked tasks, the blocking ticket and whether a queue runs. Orchestrator only: the git guard denies both to subagents, allows them only in exactly that shape with no variable exported in the same command (so an agent can't swap the gate through `QUEUE_GATE_CMD`), and denies running the script directly (rule `merge-queue`).

**One queue per machine.** A non-blocking `flock` on `<git-common-dir>/merge-queue.lock`, held for the whole run; the file records `pid <n> since <time>` for diagnostics. The OS drops the lock when the owner dies, so a stale lock never blocks. A second queue exits at once (`lock_held`).

**Selection and blocking.** A ticket with `attempt_count > 0` blocks the queue. If any exists, only the oldest such ticket may be processed, and only once it is `ready` again; until then the run reports `blocked` and lands nothing. Otherwise ready tickets go oldest `timestamp` first, then `task_id`; tickets made ready during a run are picked up in the same run. The blocking marker is `attempt_count`, not `failure`, because the post-commit hook drops `failure` on the repair commit but keeps `attempt_count`.

**Steps per ticket**, in order:

1. Head check: the branch tip equals `head_sha`, the worktree exists and is on the branch; else outcome `stale` (skipped, ticket untouched). A stale blocker keeps the queue blocked.
2. Write the in-flight marker `.backlog/queue-inflight.json` (task, branch, worktree, pre-rebase head).
3. `git rebase main` in the task worktree with `rerere.enabled=false`. Never a merge commit.
4. Codegen (`QUEUE_CODEGEN_CMD`, default `make codegen`, run with `/bin/sh -c` in the worktree); any change is committed as `chore(queue): regenerate derived files`.
5. ADR renumbering (below), committed as `docs(queue): renumber ADR 0011 to 0012`.
6. Re-mark the ticket under the ticket lock: `head_sha` = the final tip, `ready: true`, undoing the `ready: false` the post-rewrite and post-commit hooks wrote for the queue's own rebase and commits.
7. The gate (`QUEUE_GATE_CMD`, default `make check`) in the worktree.
8. The branch tip must still equal the gated head; then `make merge-ff` (fast-forward only, ADR 0009), remove the ticket, `make task-down` (best effort), append the landing log, remove the marker.

**Failures.** Each records `failure` in the ticket, sets `ready: false` and increments `attempt_count`. Kinds:

| Kind | Cause | State left behind |
| --- | --- | --- |
| `conflict` | the rebase stopped | `rebase --abort`; branch untouched; conflicted `files` recorded |
| `dirty` | uncommitted changes in the worktree | nothing touched |
| `codegen` | codegen exited non-zero, or a hook rejected the queue's codegen commit | partial output stashed (`queue: codegen output` in `git stash list`); `exit_code`, `output` |
| `renumber` | a hook rejected the renumber commit | changes stashed the same way |
| `gate` | the gate failed | rebased branch (and queue commits) kept; `exit_code`, `output` (last 200 lines) |

`failure` is `{kind, at, files?, output?, exit_code?}`. With `attempt_count` ≤ 2 the run stops with `needs-repair` and the queue stays blocked; the orchestrator starts a fresh implementer in the same worktree, which commits a fix and runs `make ready`. When `attempt_count` passes 2 (the initial attempt and 2 repair rounds failed) the ticket moves to `.backlog/parked/<task-id>.json` with its failure, its worktree is kept for inspection (`make task-down` refuses it without `FORCE=1`), and the queue continues with the next ticket. `make merge-ff` refusing (for example the owner's `main` checkout has clashing local changes) is an `error`, not the ticket's fault: no attempt counted, the run stops.

**ADR renumbering heuristic.** An ADR is `docs/adr/NNNN-slug.md`. The task's ADRs are files on the rebased branch that `main` lacks. One clashes when `main` has an ADR with the same number that is still on the branch. From the first clashing ADR on (ascending number, then name) the task's ADRs get consecutive numbers above every other ADR (with `main` at 0011, a task's 0011 and 0012 become 0012 and 0013; rewrites are simultaneous, so no chaining). References are rewritten only in lines the task added (`git diff -U0 main HEAD`), because `main`'s clashing ADR landed after the task branched, so the task's text can only mean its own ADR: old file names, `ADR NNNN`/`ADR-NNNN`, `[NNNN]` link text on a line linking the old file, the moved ADR's `# NNNN.` heading, and index rows in `docs/adr/README.md`, re-sorted by number. Limits: bare numbers in prose and references in lines the task didn't add are not rewritten; two task ADRs sharing a number map `ADR NNNN` to the first; an index row is fixed but never created.

**ADR index merges.** `.gitattributes` sets `merge=union` on `docs/adr/README.md`, so two tasks that each append a row don't conflict on rebase (both rows survive; renumbering fixes and sorts them). Side effect: two tasks editing the same row keep both versions.

**Crash safety.** `main` moves only in `make merge-ff`, so a crash at any earlier step leaves it unchanged. On start, a leftover in-flight marker means a crash: the queue aborts a rebase in progress in that worktree only (never in others, so an implementer's own rebase is safe), and if the hooks already withdrew readiness it restores `ready: true` when `git cherry` shows the branch still holds the pre-rebase patches (ignoring the queue's own `chore(queue): `/`docs(queue): ` commits). The ticket is then processed again from the rebase.

**Landing log.** `.backlog/landing.log`, append-only, one JSON line per outcome (`landed`, `needs-repair`, `parked`, `stale`, `error`) with `time`, `task_id`, `branch`, `attempt_count`; `landed` adds `old_main`, `new_main` and `teardown` (`ok` or `failed: ...`). Read by `/status` and the milestone report (00e).

**Output.** `queue: ...` progress lines, then a JSON summary as the last stdout line: `landed`, `needs_repair`, `parked`, `stale`, `errors`, `blocked`, `lock_held`. The script exits 0 (nothing needs repair), 1 (blocked or a ticket needs repair), 2 (error) or 3 (lock held), but `make` turns every non-zero exit into 2, so callers read the JSON, not the exit code.

## Consequences

- Nothing lands without the gate passing on exactly what lands; `main` stays linear, and a crash never leaves it half-moved.
- One failing ticket stops all landing until it is repaired or parked; independent work waits at most two repair rounds.
- The queue's own commits (codegen, renumbering) land as part of the task, so `main` never needs a follow-up fix.
- The renumbering is a heuristic with the limits above; a missed reference is a docs bug, not a broken build.
- Tests: `backend/tests/guards/test_merge_queue.py` drives `make queue` against throwaway repositories with the real `Makefile` and ticket hooks and a stub gate and codegen; each guard has a test that bites (no merge commit, gate required, crash leaves `main` unchanged, second queue refused, blocking, ADR clash renumbered).
