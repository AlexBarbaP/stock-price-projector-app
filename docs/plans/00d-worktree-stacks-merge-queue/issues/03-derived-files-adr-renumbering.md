# 03: Derived files and ADR renumbering in the queue

**Spec:** docs/specs/00d-worktree-stacks-merge-queue.md (user stories 12, 13, 25)

**What to build:** After the rebase, the queue regenerates `openapi.json` and the TS client and renumbers ADRs that clash with `main`, committing both as part of the task, so `main` never needs a follow-up fix.

**Blocked by:** 02

**Status:** done

- [x] `make codegen` after rebase; any diff committed on the task branch before `make check`
- [x] ADR clash (same number as an ADR already on `main`): renumber to the next free number, update links across docs and the ADR index, commit
- [x] Tests: two tasks both adding ADR 0011 → second lands as 0012 with links and index fixed; API change after rebase → regenerated files committed

## Notes for the ADR (ticket 04)

- Hook point: `rebase_and_gate` in `scripts/merge_queue.py`, after the rebase and before the gate: `regenerate` then `renumber_adrs`. Afterwards the ticket is re-marked under the ticket lock (`head_sha` = final tip, `ready: true`), undoing the post-commit hook's `ready: false` for the queue's own commits.
- Codegen: `QUEUE_CODEGEN_CMD` (default `make --no-print-directory codegen`), `/bin/sh -c` in the worktree. Any `git status --porcelain` change is committed as `chore(queue): regenerate derived files`. A non-zero exit is failure kind `codegen` (exit code, output tail); its partial output is stashed (`git stash list` shows `queue: codegen output`) so the worktree is clean for the repair. A queue commit that a hook rejects is kind `codegen` or `renumber`, changes stashed the same way. Attempt counted, queue blocked, as for other failures.
- ADR renumbering heuristic: an ADR is `docs/adr/NNNN-slug.md`. The task's ADRs are files on the rebased branch not on `main`. One clashes when `main` has an ADR with the same number that is still on the branch (renaming or deleting main's file is not a clash). From the first clashing ADR on (ascending number, then name) the task's ADRs get consecutive numbers above every other ADR (0011, 0012 with main at 0011 -> 0012, 0013; rewrites are simultaneous, so no chaining). References are rewritten only in lines the task added (`git diff -U0 main HEAD`): main's clashing ADR landed after the task branched, so the task's text can only mean its own ADR, and lines from main are untouched. In those lines: the old file names, `ADR NNNN` / `ADR-NNNN`, and `[NNNN]` link text on a line linking the old file; the moved ADR's `# NNNN.` heading; index rows (`| [NNNN](...`) in `docs/adr/README.md` sorted by number. One commit: `docs(queue): renumber ADR 0011 to 0012` (`ADRs a, b to c, d` for several).
- Index conflicts: `.gitattributes` sets `merge=union` on `docs/adr/README.md`, so two tasks appending a row each do not conflict on rebase (both rows survive; the renumber fixes and sorts them). Side effect: two tasks editing the same index row keep both versions.
- Limits: bare numbers in prose and references in lines the task did not add are not rewritten; two task ADRs sharing a number map `ADR NNNN` to the first; the index row is fixed, not created if the task never added one.
- Crash safety: recovery ignores the queue's own commits on top of the branch (subjects `chore(queue): ` / `docs(queue): `) when it checks that the branch still holds the pre-rebase patches, so a crash right after a queue commit resumes like a crash mid-rebase.
- Tests: `backend/tests/guards/test_merge_queue.py` (ticket 03 section): two tasks adding 0011, two clashing ADRs in one task, no clash, codegen diff committed and landed, codegen no diff, codegen failure, crash after a queue commit.
