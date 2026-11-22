---
name: spec
description: Grill the owner and write a spec for the local-files flow. Use when the owner wants to spec a feature or backlog item (`/spec <spec-id>`).
---

Wraps the Matt Pocock skills `grill-with-docs` then `to-spec`. Call each through the Skill tool, in that order.

What differs here:

- **Local files, no tracker.** The spec is `docs/specs/NN-name.md` in the to-spec template, plus the front matter the existing specs use (id, title, depends_on, prd_refs, modules). Status lives only in `docs/BACKLOG.md`. See `docs/agents/issue-tracker.md`.
- **Agree the test seams** with the owner during the grill and record them under Testing Decisions.
- **Update `docs/GLOSSARY.md` and `docs/adr/`** as decisions land (glossary first, then code).
- **No commits on `main`.** Write the files in a docs task: the orchestrator runs `make task-up TASK=<spec>-00-docs SLOT=<n>`, the spec edits happen in that worktree, then `make ready` and `make queue`. Never commit on `main`.
- **Status.** When the spec file has landed, `python3 scripts/backlog_report.py set-status <spec> grilled` (in the docs task). Stop there: the owner says "approved" before `/plan`, and the agent then sets `approved`.
