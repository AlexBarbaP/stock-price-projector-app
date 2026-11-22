# 02: Git guard and `make merge-ff`

**Spec:** docs/specs/00c-agent-guardrails.md (Grill Decisions 5, 6)

**What to build:** A PreToolUse hook that denies push, branch/ref deletion, `--no-verify`, history rewrites and any move of `main` except `make merge-ff`; subagents are also denied creating/switching branches. Plus the fast-forward-only merge script.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] Denies: `git push` (any form), `branch -d/-D`, `push --delete`, ref deletion, `--no-verify`, force flags, `reset`/`rebase`/`update-ref`/`filter-branch`/`filter-repo`/`reflog expire` affecting `main`, direct commits/merges onto `main` other than via `make merge-ff`
- [ ] Subagents (detected from hook input) are denied `git checkout -b`/`switch -c`/`branch <new>`/`worktree add`; the orchestrator may use the 00d scripts
- [ ] `make merge-ff BRANCH=…` fast-forwards `main` to the branch tip and refuses non-fast-forwards; allowed by exact command match
- [ ] Tests: each deny rule bites, allowed commands pass; `git push` to a dummy remote is denied by the hook; merge-ff tested in a throwaway repo (ff succeeds, diverged refuses)
