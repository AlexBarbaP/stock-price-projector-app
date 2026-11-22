# 03: Derived files and ADR renumbering in the queue

**Spec:** docs/specs/00d-worktree-stacks-merge-queue.md (user stories 12, 13, 25)

**What to build:** After the rebase, the queue regenerates `openapi.json` and the TS client and renumbers ADRs that clash with `main`, committing both as part of the task, so `main` never needs a follow-up fix.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] `make codegen` after rebase; any diff committed on the task branch before `make check`
- [ ] ADR clash (same number as an ADR already on `main`): renumber to the next free number, update links across docs and the ADR index, commit
- [ ] Tests: two tasks both adding ADR 0011 → second lands as 0012 with links and index fixed; API change after rebase → regenerated files committed
