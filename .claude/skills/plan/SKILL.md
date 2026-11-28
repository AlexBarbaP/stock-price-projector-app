---
name: plan
description: Turn an approved spec into a plan folder with tickets, task graph and milestones. Use after the owner approves a spec (`/plan <spec-id>`). If typing `/plan` opens the built-in, ask for "the project plan skill".
---

Wraps the Matt Pocock skill `to-tickets`. It blocks model invocation: read its SKILL.md from the plugin (glob `~/.claude/plugins/cache/mattpocock/mattpocock-skills/*/skills/engineering/to-tickets/SKILL.md`, newest version, or the fallback `~/.claude/plugins/marketplaces/mattpocock/skills/engineering/to-tickets/SKILL.md`) and follow it inline.

What differs here:

- **A plan is a folder**, `docs/plans/<spec-id>-<name>/`: `issues/NN-slug.md` (one ticket each, the local format of `docs/agents/issue-tracker.md`) and `plan.md`. Copy the format of `docs/plans/00e-project-skills-orchestration/plan.md`: the approval line, the Milestones table, the Task graph table (headers exact; scripts parse them) and an empty decision log. Nothing goes to a tracker.
- **Per task:** blockers, `standard` or `complex` (`complex` = Opus implementer), `UI` and `Schema` flags, estimated lines (no tests, generated code or docs). Group tasks into milestones of about 2,000 lines.
- **Notifications.** A spec that adds a notification gets a shared "what stops a duplicate" section in its plan.
- **Non-functional criteria.** Every non-functional criterion gets a measured test in some ticket.
- **Approval.** Run in the docs task worktree `.worktrees/<spec>-00` that `/spec` opened (it stays open until now; no second `task-up`). Write `Approved by the owner on <date>.` in `plan.md` only after the owner approves the plan, then `python3 scripts/backlog_report.py set-status <spec> planned`.
- **No commits on `main`.** Then, once: commit everything in that worktree (spec, glossary, ADRs, plan, BACKLOG row) with `git -C .worktrees/<spec>-00 add -A` and `git -C .worktrees/<spec>-00 commit -m "docs(<spec>): spec and plan"`, run `cd .worktrees/<spec>-00 && make ready`, then `make queue` from the main checkout.
