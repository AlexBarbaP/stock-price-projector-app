# 09: backlog_check.py fixes from the M1 review and leftovers

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** M1 milestone review (fix-forward) and recorded leftovers; findings text: `/private/tmp/claude-501/-Users-alexbarba-projects-stock-price-projector-app/2088d093-79d1-4cd4-b2ca-0b898800bb8b/scratchpad/M1-findings.md`

**Scope:** Files: `scripts/backlog_check.py`, its tests, the plan.md `check` row if callers see a change.

**Status:** open

- [ ] Leftover: one `git diff -U0` call for all changed paths instead of one per file (split output by the `--name-only -z` order or parse `diff --git` headers robustly with `-z`-safe handling); keep the space/quoted/binary/mode tests green
- [ ] Leftover: slash-joined names in spec/PRD (`numpy/pandas`) clear every name while `@scope/name` still does not clear bare `name`
- [ ] Finding 9: `check --role implementer --live` (or `--since` with uncommitted) so the orchestrator can catch files the implementer left uncommitted; document in plan.md
- [ ] `make check` green
