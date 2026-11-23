# 08: backlog.py and backlog_report.py fixes from the M1 review

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** M1 milestone review (fix-forward) and recorded leftovers; findings text: `/private/tmp/claude-501/-Users-alexbarba-projects-stock-price-projector-app/2088d093-79d1-4cd4-b2ca-0b898800bb8b/scratchpad/M1-findings.md`

**Scope:** Files: `scripts/backlog.py`, `scripts/backlog_report.py`, their tests, and the plan.md contract rows they change.

**Status:** open

- [ ] Finding 2 (script part): `close` refusal and `live_status` use settled (terminal, or held behind a parked/abandoned task), not terminal; `close` lists held tasks in the end-of-spec report
- [ ] Finding 6: `sync` accepts a parked file or landing-log entry only when its `branch` matches `task/<spec>-<NN>-<slug>` of the plan task; test with a stray parked file of another branch
- [ ] Finding 8: end-of-spec report lists auto leftovers that were never built too (any leftover not marked built)
- [ ] Finding 10: `milestone` JSON gains `range` (first old_main..last new_main of the milestone's landings)
- [ ] Finding 12: `parse_plan` rejects a blocker in a later milestone than its task and a missing `## Decision log` heading/table header; `add-task --blocked-by` refuses a blocker in a later milestone
- [ ] Leftover: `close` commits owner-sized leftovers into a `## Leftovers` table in plan.md (what, where, why, lines, schema, dependency) so they survive the clone
- [ ] Leftover: plan parser rejects IDs 00 and 99; docstring documents same-ID-same-slug dedupe; test for a different-slug collision (exit 2); `mark` pending→hard-stop needs no slot
- [ ] Leftover: `leftover` gains `--built` marker or `leftovers mark-built` so cleanup-built leftovers are not reported as owner work (pick the simplest; document in plan.md)
- [ ] `make check` green; tests through the CLI seam
