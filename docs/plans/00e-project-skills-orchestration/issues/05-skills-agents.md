# 05: Project skills, agent definitions, local tracker config, CLAUDE.md

**Spec:** docs/specs/00e-project-skills-orchestration.md (Grill Decisions override the body)
**Plan:** docs/plans/00e-project-skills-orchestration/plan.md ("Shared contract for tickets 02–05" is binding)

**What to build:** The five project skills and the role agents, wired to the backlog scripts' commands as specified in plan.md (the scripts are built in parallel by 02–04; use the contract, not their code).

**Blocked by:** 01

**Status:** open

- [ ] `.claude/skills/{spec,plan,build,milestone,status}/SKILL.md`, each naming the Matt Pocock skill it wraps (grill-with-docs → to-spec; to-tickets; implement-spec; code-review + make gate; none) and what it changes (local files, plan folder, merge queue instead of PRs, no commits on main: docs task `<spec>-00-docs`, closing task `<spec>-99-close`)
- [ ] `/build` describes the full orchestrator loop: `approved` → `init` → `next` → `make task-up` → implementer (model per `next`) → `backlog_check.py check --role implementer` → reviewer (`/code-review` Standards + Spec, ≤2 rounds; re-review blocks only on unfixed finding, regression or unmet criterion; rest → `leftover`) → doc-writer + its check → commit → `make ready` → `make queue` → `sync`; hard stops hold only that task and its dependents (file + terminal, no push notification); silence via `stale` checked ≥ every 20 min with a long wakeup fallback; resume via `init`; milestone end → `/milestone`; end → cleanup milestone from `leftovers` auto, closing task, end-of-spec report, `retro`
- [ ] `/milestone`: `make gate` on main, fresh milestone-reviewer over the milestone diff (correctness + architecture: aggregates, ports, events, glossary), `gate-result`, fix-forward tasks via `add-task`, `report`
- [ ] `/status`: runs `backlog_report.py status`
- [ ] `.claude/agents/{explorer,implementer,reviewer,doc-writer,milestone-reviewer}.md` with `tools` and `model` frontmatter per spec table (explorer haiku read-only; implementer sonnet; reviewer and milestone-reviewer opus read-only + Bash for tests; doc-writer sonnet); no Fable anywhere
- [ ] `docs/agents/issue-tracker.md` (local files: specs in docs/specs, plans as docs/plans/<spec>/plan.md + issues/), `docs/agents/triage-labels.md`, `docs/agents/domain.md` (GLOSSARY + docs/adr), as setup-matt-pocock-skills would write for a local tracker; CLAUDE.md gains `## Agent skills` pointing at them
- [ ] CLAUDE.md gains a `## Workflow` section: the flow, conventional commits, glossary terms, never push, scope rule (W16: found work → leftover unless acceptance criteria need it), decisions → `backlog_report.py decision`; and `Where things live` matches the plan layout
- [ ] A small test (`backend/tests/guards/test_project_skills.py`) checks the skills and agents exist, have frontmatter, and no file sets a Fable model
