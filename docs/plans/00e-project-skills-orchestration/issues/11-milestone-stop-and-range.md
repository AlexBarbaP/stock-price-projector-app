# 11: Milestone-level gate stop and milestone range

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** cleanup milestone from auto leftovers (`python3 scripts/backlog_report.py leftovers 00e`, items named below)

**Scope:** Files: `scripts/backlog.py`, its tests, `.claude/skills/milestone/SKILL.md`, the plan.md contract rows they change.

**Status:** open

- [ ] Leftover 8: the flaky/environmental gate hard stop in /milestone is milestone-level: it writes the hard-stop file (`backlog_check.py raise` with no task, or a milestone form) and never marks a landed task `hard-stop`. `backlog.py mark` refuses to move a `landed` task to any other state (exit 2, clear message); test through the CLI
- [ ] Leftover 12: `milestone_range` covers only landings of tasks in that milestone, so fix-forward added to a closed milestone, or later milestones, never widen another milestone's range; test
- [ ] `make check` green
