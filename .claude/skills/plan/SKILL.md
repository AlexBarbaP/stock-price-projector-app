---
name: plan
description: Turn an approved spec into a plan folder with tickets, task graph and milestones. Use after the owner approves a spec (`/plan <spec-id>`).
---

Wraps the Matt Pocock skill `mattpocock-skills:to-tickets`. Call it through the Skill tool.

What differs here:

- **A plan is a folder**, `docs/plans/<spec-id>-<name>/`: `issues/NN-slug.md` (one ticket each, the local format of `docs/agents/issue-tracker.md`) and `plan.md`. Copy the format of `docs/plans/00e-project-skills-orchestration/plan.md`: the approval line, the Milestones table, the Task graph table (headers exact; scripts parse them) and an empty decision log. Nothing goes to a tracker.
- **Per task:** blockers, `standard` or `complex` (`complex` = Opus implementer), `UI` and `Schema` flags, estimated lines (no tests, generated code or docs). Group tasks into milestones of about 2,000 lines.
- **Approval.** Run in the docs task worktree `.worktrees/<spec>-00-docs` that `/spec` opened (it stays open until now; no second `task-up`). Write `Approved by the owner on <date>.` in `plan.md` only after the owner approves the plan, then `python3 scripts/backlog_report.py set-status <spec> planned`.
- **No commits on `main`.** Then, once: commit everything in that worktree (spec, glossary, ADRs, plan, BACKLOG row) with `git -C .worktrees/<spec>-00-docs add -A` and `git -C .worktrees/<spec>-00-docs commit -m "docs(<spec>): spec and plan"`, run `cd .worktrees/<spec>-00-docs && make ready`, then `make queue` from the main checkout.
