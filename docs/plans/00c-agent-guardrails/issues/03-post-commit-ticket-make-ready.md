# 03: Post-commit ticket hook and `make ready`

**Spec:** docs/specs/00c-agent-guardrails.md (Grill Decisions 1–3; merge-queue ticket interface)

**What to build:** Every task-branch commit writes or replaces a merge-queue ticket in `.backlog/queue/` with `ready: false`; `make ready` marks it ready. Git hooks are installed via a shared hooks path so every worktree gets pre-commit (gitleaks) and post-commit.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] `make hooks` installs pre-commit + post-commit for the clone and all its worktrees (shared hooks path / pre-commit `--hook-type post-commit`)
- [ ] Ticket fields: task id, spec id, branch, worktree path, head SHA, ready, timestamp, attempt count; task/spec ids derived from the branch naming convention (document it)
- [ ] No ticket for commits on `main`; a new commit replaces the ticket and resets ready to false
- [ ] `make ready` sets `ready: true` only if the ticket's head equals the current HEAD
- [ ] ADR: merge-queue ticket format (shared with 00d)
- [ ] Tests in a throwaway repo cover all of the above
