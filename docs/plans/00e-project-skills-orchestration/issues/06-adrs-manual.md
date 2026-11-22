# 06: ADRs, manual and the smoke-run fixture

**Spec:** docs/specs/00e-project-skills-orchestration.md (Grill Decisions override the body)
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md ("Shared contract for tickets 02–05" is binding)

**What to build:** The ADRs from the spec, the user manual page for the workflow, and a tiny fixture spec + plan for the supervised smoke `/build`.

**Blocked by:** 02, 03, 04, 05

**Status:** open

- [ ] ADRs (template in docs/adr/, next free numbers, index updated): project skills wrap Matt Pocock's skills for local files; plan file format; orchestrator roles and models; hard-stop rules; `.backlog/` layout and run state
- [ ] `docs/manual/` page on the build workflow (commands, approval, hard stops, status, when to push) and `code-area-map.md` row(s)
- [ ] Fixture under `backend/tests/guards/fixtures/smoke/`: a spec and plan folder with 4 trivial tasks (one ui, one schema-flagged additive, one depending on another), plus manual steps for running the smoke `/build` in a throwaway clone
- [ ] CLAUDE.md make/scripts tables mention the three backlog scripts
