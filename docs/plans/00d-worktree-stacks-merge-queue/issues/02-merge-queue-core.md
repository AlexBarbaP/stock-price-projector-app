# 02: Merge queue core

**Spec:** docs/specs/00d-worktree-stacks-merge-queue.md (Grill Decisions 2–4)

**What to build:** `make queue` lands ready tickets one at a time by rebase + `make check` + `make merge-ff`, blocks on a failing ticket until it lands or is parked, and is crash-safe.

**Blocked by:** 01

**Status:** done

- [x] Machine-wide lock; a second queue refuses; stale lock (dead owner) released
- [x] Picks ready tickets in a stable order; a failed-but-not-parked ticket is always processed first (blocking)
- [x] Per ticket: head SHA matches branch → rebase onto `main` (rerere off) → `make check` in the worktree → `make merge-ff` → remove ticket → `make task-down` → landing-log line
- [x] On conflict or gate failure: abort cleanly, record failure (files or gate output) in the ticket, `ready: false`, `attempt_count += 1`, exit non-zero with a readable outcome; queue stays blocked
- [x] After 2 failed repair rounds: move to `.backlog/parked/` with details, keep worktree, continue with the next ticket
- [x] Crash before merge-ff leaves `main` unchanged; restart resumes the in-flight ticket
- [x] Machine-readable outcome output (landed / needs-repair / parked) for the orchestrator
- [x] Tests with stub gate and throwaway repo, each guard biting (no merge commits, gate required, crash safety, second queue refused, blocking)

## Notes for the ADR (ticket 04: "Merge queue steps and failure handling", and the ADR 0008 extension)

- Entry points: `make queue` (`scripts/merge_queue.py run`), `make queue-status`. Gate command from `QUEUE_GATE_CMD` (default `make --no-print-directory check`), run with `/bin/sh -c` in the task worktree.
- Machine-wide lock: non-blocking `flock` on `<git-common-dir>/merge-queue.lock`, held for the whole run; the file records `pid <n> since <time>` for diagnostics. A dead owner's flock is released by the OS, so no stale-lock cleanup is needed.
- Ticket fields the queue adds (extends ADR 0008): `failure` = `{kind: conflict|gate|dirty, at, files?, output?, exit_code?}` (output = last 200 lines). The post-commit hook drops `failure` on the repair commit but keeps `attempt_count`, so **`attempt_count > 0` is the blocking marker**, not `failure`.
- Selection: if any ticket has `attempt_count > 0`, only the oldest such ticket may be processed (when `ready`); if it isn't ready the run reports `blocked` and lands nothing. Otherwise ready tickets oldest `timestamp` first, then `task_id`. Tickets made ready during a run are picked up in the same run.
- Head check: branch tip must equal `head_sha`, the worktree must exist and be on the branch; else outcome `stale` (skipped, ticket untouched, logged). A stale blocker keeps the queue blocked.
- After its own rebase the queue rewrites the ticket under the ticket lock (`head_sha` = rebased tip, `ready: true`), undoing the post-rewrite hook's `ready: false`; so a crash during the gate resumes. Before `make merge-ff` the branch tip must still equal the gated head.
- Failure: conflict -> `rebase --abort`, conflicted files recorded, branch untouched; gate failure -> rebased branch kept; uncommitted changes in the worktree -> kind `dirty`. Each sets `ready: false`, `attempt_count += 1`. `attempt_count > 2` (initial + 2 repair rounds) -> ticket moved to `.backlog/parked/<task-id>.json`, worktree kept, queue continues; otherwise the run stops with `needs-repair` (blocked).
- `make merge-ff` refusing (e.g. the owner's `main` checkout has conflicting local changes) is an `error`, not the ticket's fault: no attempt counted, run stops, exit 2.
- Crash safety: `main` moves only in `make merge-ff`. `.backlog/queue-inflight.json` (task, branch, worktree, pre-rebase head) is written before the rebase and removed after the outcome. On start, a leftover marker means a crash: abort a rebase in progress in that worktree (only there, never in other worktrees, so an implementer's own rebase is safe), and if the post-rewrite hook had already withdrawn readiness, restore `ready: true` when `git cherry` shows the branch holds the same patches as the pre-rebase head.
- Landing log `.backlog/landing.log`: one JSON line per ticket outcome (`landed`, `needs-repair`, `parked`, `stale`, `error`) with `time`, `task_id`, `branch`, `attempt_count`; `landed` adds `old_main`, `new_main`, `teardown` (`ok` or `failed: ...`; `make task-down` is best-effort).
- Output: `queue: ...` lines, then a JSON summary as the last stdout line (`landed`, `needs_repair`, `parked`, `stale`, `errors`, `blocked`, `lock_held`). Script exit codes 0 / 1 blocked or needs repair / 2 error / 3 lock held; through `make` every non-zero becomes 2, so callers read the summary.
- Not here (ticket 03): `make codegen` + ADR renumbering between rebase and gate (`rebase_and_gate` in the script is the place).
- Tests: `backend/tests/guards/test_merge_queue.py` (throwaway repos, real Makefile, real ticket hooks via pre-commit, stub gate).
