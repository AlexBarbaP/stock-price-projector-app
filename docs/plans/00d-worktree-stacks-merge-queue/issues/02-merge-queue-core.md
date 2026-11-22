# 02: Merge queue core

**Spec:** docs/specs/00d-worktree-stacks-merge-queue.md (Grill Decisions 2–4)

**What to build:** `make queue` lands ready tickets one at a time by rebase + `make check` + `make merge-ff`, blocks on a failing ticket until it lands or is parked, and is crash-safe.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] Machine-wide lock; a second queue refuses; stale lock (dead owner) released
- [ ] Picks ready tickets in a stable order; a failed-but-not-parked ticket is always processed first (blocking)
- [ ] Per ticket: head SHA matches branch → rebase onto `main` (rerere off) → `make check` in the worktree → `make merge-ff` → remove ticket → `make task-down` → landing-log line
- [ ] On conflict or gate failure: abort cleanly, record failure (files or gate output) in the ticket, `ready: false`, `attempt_count += 1`, exit non-zero with a readable outcome; queue stays blocked
- [ ] After 2 failed repair rounds: move to `.backlog/parked/` with details, keep worktree, continue with the next ticket
- [ ] Crash before merge-ff leaves `main` unchanged; restart resumes the in-flight ticket
- [ ] Machine-readable outcome output (landed / needs-repair / parked) for the orchestrator
- [ ] Tests with stub gate and throwaway repo, each guard biting (no merge commits, gate required, crash safety, second queue refused, blocking)
