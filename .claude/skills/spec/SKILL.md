---
name: spec
description: Grill the owner and write a spec for the local-files flow. Use when the owner wants to spec a feature or backlog item (`/spec <spec-id>`).
---

Wraps the Matt Pocock skills `grill-with-docs` then `to-spec`, in that order. Both block model invocation: read each SKILL.md from the plugin (glob `~/.claude/plugins/cache/mattpocock/mattpocock-skills/*/skills/engineering/<name>/SKILL.md`, newest version, or the fallback `~/.claude/plugins/marketplaces/mattpocock/skills/engineering/<name>/SKILL.md`) and follow it inline. For the grill you may instead call the invocable `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling` through the Skill tool.

What differs here:

- **Local files, no tracker.** The spec is `docs/specs/NN-name.md` in the to-spec template, plus the front matter the existing specs use (id, title, depends_on, prd_refs, modules). Status lives only in `docs/BACKLOG.md`. See `docs/agents/issue-tracker.md`.
- **Agree the test seams** with the owner during the grill and record them under Testing Decisions.
- **Update `docs/GLOSSARY.md` and `docs/adr/`** as decisions land (glossary first, then code).
- **No commits on `main`; one docs task for the whole spec-to-plan phase.** The orchestrator runs `make task-up TASK=<spec>-00-docs SLOT=<n>` once (`<n>` is any free slot 1-3; `make task-list` shows them) and keeps that worktree (`.worktrees/<spec>-00`) open through the grill, the owner's approval and `/plan`; a second `task-up` for the same task is refused. Write the spec there.
- **Status.** In that worktree run `python3 scripts/backlog_report.py set-status <spec> grilled`. Do not commit yet. When the owner says "approved", run `set-status <spec> approved` and continue with `/plan` in the same worktree. The single commit (`git -C .worktrees/<spec>-00 commit ...`), `cd .worktrees/<spec>-00 && make ready` and `make queue` happen at the end of `/plan`.
