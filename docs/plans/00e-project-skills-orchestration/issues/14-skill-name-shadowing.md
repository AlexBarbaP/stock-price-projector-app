# 14: Project skills vs built-in /status and /plan

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** cleanup milestone from auto leftovers (`python3 scripts/backlog_report.py leftovers 00e`, items named below)

**Scope:** Files: `.claude/skills/status/`, `.claude/skills/plan/`, any file naming them (CLAUDE.md, `.claude/skills/*/SKILL.md`, `backend/tests/guards/test_project_skills.py`); manual changes go to the doc-writer.

**Status:** open

- [ ] Leftover 6: decide whether the project skills `status` and `plan` are reachable despite the Claude Code built-in commands `/status` and `/plan`. Evidence: the Skill tool lists both project skills by name in an orchestrator session. Default (recommended): keep the names and the skills invocable through the Skill tool; add one line to each SKILL.md description and to CLAUDE.md's Workflow section saying that if typing `/status` or `/plan` opens the built-in, ask for "the project status skill" / "the project plan skill" instead. Rename only if you find hard evidence the Skill tool cannot reach them
- [ ] Record the choice with `python3 scripts/backlog_report.py decision 00e --task 14 ...` (orchestrator does this from your report)
- [ ] Review 11-r1: `.claude/skills/build/SKILL.md` Hard stops section gets one line: a milestone-level gate stop (from /milestone, keyed to a landed task) is never `mark`ed hard-stop or implementing; answer it with `backlog_check.py answer` and rerun the gate
- [ ] `make check` green (test_project_skills stays green)
