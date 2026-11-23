# 12: Pin the batched diff format

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** cleanup milestone from auto leftovers (`python3 scripts/backlog_report.py leftovers 00e`, items named below)

**Scope:** Files: `scripts/backlog_check.py`, its tests, the plan.md `check` row if wording changes.

**Status:** open

- [ ] Leftover 10: the batched `git diff -U0` call pins `--submodule=short` (and `--no-ext-diff --no-color`) or verifies each header path against the `--name-only -z` list, so a user `diff.submodule=log` config cannot misattribute lines; test with that config set in the test repo
- [ ] Docstring/help: `--live` states it is ignored with `--since` and for the reviewer role
- [ ] `make check` green
