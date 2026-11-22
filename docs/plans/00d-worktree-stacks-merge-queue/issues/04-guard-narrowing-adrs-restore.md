# 04: Git guard narrowing, ADRs and restoring protections

**Spec:** docs/specs/00d-worktree-stacks-merge-queue.md (Grill Decision 8)

**What to build:** Close the 00c TODO: the orchestrator may create/remove worktrees and task branches only via `make task-up` / `make task-down`; record the design in ADRs; restore the owner's protections as the last step.

**Blocked by:** 02, 03

**Status:** done (restore deferred to post-review)

- [x] git guard: `git worktree add|remove`, `checkout -b`/`switch -c`/`branch <new>` denied for the orchestrator too; `make task-up|task-down|queue` allowed in exact shapes; tests
- [x] ADRs: worktree stacks and port slots; merge queue steps and failure handling (blocking, parking); index updated; CLAUDE.md and manual updated
- [ ] Last step: `.claude/settings.json` protections restored (as the owner lifted them), settings test green, `make check` passes (deferred to post-review: the owner restores the protections after the code review)
