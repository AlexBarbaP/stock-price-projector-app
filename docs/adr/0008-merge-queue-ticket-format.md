# 0008. Merge-queue ticket format

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Spec 00c writes a ticket for every task-branch commit; spec 00d's merge queue reads those tickets, orders them, and lands the ready ones on `main`. The two specs need one agreed format so the queue never guesses. Tasks run in parallel git worktrees, so tickets from all of them must land in one place.

## Decision

**Location and name.** `.backlog/queue/<task-id>.json` in the main repository's checkout (the parent of `git rev-parse --git-common-dir`), whichever worktree committed. `.backlog/` is git-ignored. One file per task; the file name is the task id, so `task_id` is unique across the queue.

**One branch per task id.** The first task branch to write a ticket owns it (its `branch` field). A commit on a different branch with the same `<spec-id>-<NN>` (another slug) does not overwrite it: the writer prints a loud `queue_ticket: WARNING: ... NOT overwritten` line to stderr and the commit still succeeds; `make ready` on that branch refuses ("belongs to branch ..."). To restart a task under a new slug, 00d (or the owner) removes or parks the old ticket first. We chose this over putting the slug in the file name because it keeps `task_id` a unique key for 00d and makes a duplicate branch a visible error instead of two competing tickets.

**Branch convention.** Task branches are named `task/<spec-id>-<NN>-<slug>`: spec id is two digits plus an optional letter (`00c`, `08`), `NN` is the two-digit ticket number, slug is lowercase letters, digits and hyphens. Example: `task/00c-03-ticket-hook` gives spec id `00c` and task id `00c-03`. Commits on `main` or on any other branch write no ticket (the hook prints a one-line note to stderr and exits 0; a post-commit hook never fails a commit).

**Schema** (JSON object, all fields always present):

| Field | Type | Meaning |
| --- | --- | --- |
| `task_id` | string | `<spec-id>-<NN>`, for example `00c-03` |
| `spec_id` | string | for example `00c` |
| `branch` | string | task branch name |
| `worktree_path` | string | absolute path of the worktree that made the commit |
| `head_sha` | string | full SHA of the commit the ticket describes |
| `ready` | boolean | true only after `make ready` ran at exactly `head_sha` |
| `timestamp` | string | UTC ISO 8601, `YYYY-MM-DDTHH:MM:SSZ`, time of the last write (commit, rewrite or `make ready`) |
| `attempt_count` | integer | repair rounds so far; starts at 0 |

**Lifecycle.**

1. Every commit on a task branch (post-commit hook) and every history rewrite of it (post-rewrite hook: `git rebase`, `git commit --amend`), both installed by `make hooks` via pre-commit, replaces the ticket: new `head_sha`, `timestamp`, `ready: false`. `attempt_count` is carried over from the existing ticket. During a rebase HEAD is detached, so the per-pick post-commit runs are silent no-ops; post-rewrite runs once the branch points at the new head.
2. `make ready` sets `ready: true` and a fresh `timestamp` only if the ticket belongs to the current branch and its `head_sha` equals the current worktree HEAD; otherwise it fails with a one-line reason ("commit first", "no ticket for this branch", "belongs to branch ...", or the git command that failed).
3. Writes are atomic (temp file, then rename).
4. **Locking.** Every read-modify-write of a ticket holds an exclusive advisory lock: `fcntl.flock(LOCK_EX)` on `.backlog/queue/.lock` (created on first use; not a ticket, since tickets are `*.json`). The writer and `make ready` take it; **00d's queue must take the same lock** around reading, updating (`attempt_count`, failure details) and removing tickets, so a commit and a queue step can't interleave.
5. **Never silent.** The writer never fails a commit (it always exits 0), but when it can't write the ticket it prints `queue_ticket: WARNING: merge-queue ticket NOT written to <path>: <error>` to stderr. A sandboxed worktree session can write the main checkout's `.backlog/queue/` only if its sandbox allows that path (ADR 0009).

**Ownership.** 00c writes tickets and sets `ready`. 00d reads them, takes only `ready: true`, orders them, increments `attempt_count`, may add failure details, and removes (lands) or moves them to `.backlog/parked/`. If 00d adds fields, it extends this ADR; 00c's writer preserves only `attempt_count` on rewrite.

## Consequences

The queue has one directory to scan and a stable schema. A new commit always withdraws readiness, so half-finished work never lands. Branches that do not follow the convention are invisible to the queue, so the worktree script in 00d must create branches with this naming. Extra fields added by the queue are dropped when a commit rewrites the ticket, which is intended: the new head starts a clean round, except the attempt count.

## Update 2026-11-22: fields and markers the merge queue adds (spec 00d)

The queue ([ADR 0012](0012-merge-queue-steps-and-failure-handling.md)) extends the schema with one optional field:

| Field | Type | Meaning |
| --- | --- | --- |
| `failure` | object, only after a failed attempt | `{kind, at, files?, output?, exit_code?, stash?, reason?}`: `kind` is `conflict`, `gate`, `dirty`, `codegen`, `renumber` or (parked only) `stale-blocker`; `at` UTC ISO 8601; `files` the conflicted, dirty or broken paths; `output` the last 200 lines of the failing command; `exit_code` its exit code; `stash` the commit SHA of the stash holding the queue's partial output (`git stash apply <sha>`); `reason` why a stale blocker was parked |

- A failure also sets `ready: false` and increments `attempt_count`. The writer drops `failure` on the next commit (the repair) and keeps `attempt_count`, so **`attempt_count > 0` marks the ticket that blocks the queue**, not `failure`.
- **Re-marking.** After its own rebase and its own commits (`chore(queue): ...`, `docs(queue): ...`), which make the post-rewrite and post-commit hooks write `ready: false`, the queue rewrites the ticket under the ticket lock with `head_sha` = the new tip and `ready: true`. This is the only writer other than `make ready` that sets `ready: true`.
- **Parking.** A ticket that fails after 2 repair rounds (or blocks with its branch or worktree gone) moves, with its `failure`, to `.backlog/parked/<task-id>.json`; `make task-down` refuses a parked task without `FORCE=1`, and with it removes the parked file too (abandons the task). The writer writes **no** ticket for a task id that is parked (loud `WARNING ... parked` on stderr; the commit still succeeds), so a parked task can't re-enter the queue with a fresh `attempt_count`.
- **In-flight marker.** `.backlog/queue-inflight.json` (`task_id`, `branch`, `worktree`, pre-rebase head, and `landing` with the gated SHA and old `main` just before `make merge-ff`) exists only while the queue processes a ticket; a leftover marker on start means a crash, and the queue recovers that ticket first.
- The queue takes the ticket lock (`.backlog/queue/.lock`) for every ticket read-modify-write, as point 4 requires.

## Update 2026-11-28 (spec 13 docs task): `make ready` refuses a branch that conflicts with `main`

Point 2 gains a check. Before marking the ticket ready, `make ready` runs `git merge-tree --write-tree` (git 2.38 or later) of `main` and the current HEAD. If they would conflict, it refuses, names the conflicting files and leaves the ticket at `ready: false`. The check writes only objects, never refs, the index or the worktree. It catches merge conflicts before a queue attempt is spent. The queue still rebases commit by commit, so its own conflict handling (failure kind `conflict`) stays.
