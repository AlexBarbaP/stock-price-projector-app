# 02: Agent and plan-skill rules

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decisions 19, 22, 23 and the squash trailer from 24. Text changes only, in `.claude/agents/` and `.claude/skills/`, kept short in the files' existing prose style.

- **Implementer agent:**
  - The final report gains a "Mutation check" section: for each new test, the code that was broken and how the test failed.
  - Always use `git -C <literal path>`, never `cd` or shell variables in git or file-write commands, because the guards can't resolve them.
- **Reviewer agent:**
  - A new guard or bug-fix test with no mutation-check entry is blocking. Other tests without an entry are non-blocking.
  - Grep `docs/adr/` before claiming no ADR covers something.
- **Plan skill:**
  - Any spec that adds a notification gets a shared "what stops a duplicate" section in its plan.
  - Every non-functional criterion gets a measured test in some ticket.
- **Build skill:** the merge-round squash step adds the trailer `Merge-round: squash` to the squashed commit. ADR 0015's 2026-11-28 update describes it. If the build skill has no squash step, add one sentence where fix rounds are described.

**Blocked by:** —

**Status:** open

- [ ] Each rule appears once, in the file named above, and quotes ADR 0015 where it changes the role check
- [ ] No other files change
