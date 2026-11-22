# 0008. Merge-queue ticket format

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Spec 00c writes a ticket for every task-branch commit; spec 00d's merge queue reads those tickets, orders them, and lands the ready ones on `main`. The two specs need one agreed format so the queue never guesses. Tasks run in parallel git worktrees, so tickets from all of them must land in one place.

## Decision

**Location and name.** `.backlog/queue/<task-id>.json` in the main repository's checkout (the parent of `git rev-parse --git-common-dir`), whichever worktree committed. `.backlog/` is git-ignored. One file per task; the file name is the task id.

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
| `timestamp` | string | UTC ISO 8601, `YYYY-MM-DDTHH:MM:SSZ`, time of the last write |
| `attempt_count` | integer | repair rounds so far; starts at 0 |

**Lifecycle.**

1. Every commit on a task branch (post-commit hook, installed by `make hooks` via pre-commit) replaces the ticket: new `head_sha`, `timestamp`, `ready: false`. `attempt_count` is carried over from the existing ticket.
2. `make ready` sets `ready: true` only if the ticket's `head_sha` equals the current worktree HEAD; otherwise it fails ("commit first" or "no ticket for this branch").
3. Writes are atomic (temp file, then rename).

**Ownership.** 00c writes tickets and sets `ready`. 00d reads them, takes only `ready: true`, orders them, increments `attempt_count`, may add failure details, and removes (lands) or moves them to `.backlog/parked/`. If 00d adds fields, it extends this ADR; 00c's writer preserves only `attempt_count` on rewrite.

## Consequences

The queue has one directory to scan and a stable schema. A new commit always withdraws readiness, so half-finished work never lands. Branches that do not follow the convention are invisible to the queue, so the worktree script in 00d must create branches with this naming. Extra fields added by the queue are dropped when a commit rewrites the ticket, which is intended: the new head starts a clean round, except the attempt count.
