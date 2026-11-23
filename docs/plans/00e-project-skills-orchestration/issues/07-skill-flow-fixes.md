# 07: Skill flow fixes from the M1 review

**Spec:** docs/specs/00e-project-skills-orchestration.md
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md
**Source:** M1 milestone review (fix-forward) and recorded leftovers; findings text: `/private/tmp/claude-501/-Users-alexbarba-projects-stock-price-projector-app/2088d093-79d1-4cd4-b2ca-0b898800bb8b/scratchpad/M1-findings.md`

**Scope:** Files: `.claude/skills/*/SKILL.md`, `.claude/agents/*.md`, `docs/manual/build-workflow.md`, `docs/adr/0013-*.md` (only those).

**Status:** open

- [ ] Finding 1: the wrapped skills `implement-spec`, `grill-with-docs`, `to-spec`, `to-tickets`, `retro` have `disable-model-invocation: true`. The skills must say to read their SKILL.md from the plugin (glob `~/.claude/plugins/**/mattpocock*/**/skills/engineering/<name>/SKILL.md` or the marketplace path) and follow it, or call the invocable parts (`grilling` + `domain-modeling` for grill-with-docs). For retro: follow its SKILL.md inline. ADR 0013 gets one line on this
- [ ] Finding 2 (skill part): /build loops until `next` reports `all_terminal` (settled), and before `close` marks every `held` task `abandoned` with a note
- [ ] Finding 3: spell out the queue repair round: `mark <NN> implementing --agent <id>` → implementer (gets the ticket `failure`) → `backlog_check.py check --role implementer` → commit → `cd .worktrees/<spec>-<NN> && make ready` → `mark ready` → `make queue` → `sync`
- [ ] Finding 5: after the closing task lands, run `make gate` again and record `gate-result` for the last milestone so `/status` shows the gate on current main; manual says the same
- [ ] Finding 7: skip turning leftovers into a cleanup milestone when a `cleanup` milestone already exists (resume)
- [ ] Finding 11: a failing gate with no fix-forward work (flaky or environmental) reruns only `make gate`; after two such failures raise a hard stop (`kind: agent`) instead of a new review
- [ ] Finding 13: `make task-up TASK=<spec>-99-close SLOT=<n>` with a free slot from `next`/slots; doc-writer with no changes → skip the doc commit; fix-forward ticket FILE written under `.backlog/<spec>/tasks-draft/` (main checkout), not the repo; manual: during a hard stop independent tasks of the current milestone keep running, later milestones wait
- [ ] Run the implementer check live (findings 9): /build runs `check --role implementer --since <base>` after the implementer so uncommitted leftovers are caught, if 08/09 add that; otherwise state that the implementer must leave a clean tree
- [ ] `make check` green
