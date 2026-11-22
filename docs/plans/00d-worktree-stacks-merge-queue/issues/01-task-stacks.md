# 01: Task stacks — `make task-up` / `make task-down`

**Spec:** docs/specs/00d-worktree-stacks-merge-queue.md (Grill Decisions 5–8)

**What to build:** The orchestrator creates an isolated task worktree with one command and removes it with another; each gets its own compose project, volume and slot ports, and nothing is left behind.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] `make task-up TASK=<spec-id>-<NN>-<slug> SLOT=<1..3>` (protected script in `scripts/`) creates `.worktrees/<spec-id>-<NN>/` on branch `task/<spec-id>-<NN>-<slug>` from `main`; validates inputs
- [ ] Writes the worktree's git-ignored env file: `COMPOSE_PROJECT_NAME`, volume name, ports = defaults + 100 × slot; starts no stack
- [ ] Slot registry in `.backlog/` (locked): used slot and slot outside 1–3 refused; stale entries (worktree gone) cleanable
- [ ] Hooks work in the new worktree (a commit there writes its merge-queue ticket)
- [ ] `make task-down TASK=…` stops a running stack if any, removes its volume, the worktree and the slot entry; refuses while the ticket is parked unless `FORCE=1`
- [ ] `.worktrees/` git-ignored and excluded by ruff, pyright, ESLint, Prettier, Vitest, gitleaks, the fake-identifier scan and import-linter
- [ ] Tests (throwaway repo; Docker only for the running-stack teardown case)
