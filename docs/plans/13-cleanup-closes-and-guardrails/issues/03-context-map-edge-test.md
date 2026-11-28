# 03: Context map edges checked against real subscriptions

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** an architecture test in the backend suite (spec decision 20).

- It parses the mermaid `flowchart` block of `docs/context-map.md` into (publisher module, event, subscriber module) triples.
  - The labels are slash-separated, with parenthetical annotations dropped.
  - The diagram's abbreviated names (for example "Edited", "Imported" after "TransactionRecorded /") are expanded by an explicit table in the test.
  - Dotted dead-letter edges become (publisher, EventDeadLettered, notifications).
- It collects the real triples from every `subscribe` and `subscribe_many` call in `backend/src/app` by AST:
  - the subscriber is the module making the call;
  - the publisher is the module whose domain defines the event class.
- Self-subscriptions are excluded on both sides.
- The test fails when the two sets differ, and lists the missing and extra edges.
- If the real tree differs today, fix `docs/context-map.md` in this task (doc-writer), not the test.

**Blocked by:** —

**Status:** open

- [ ] Passes on the real tree
- [ ] A planted copy with one edge removed, and one with an extra edge, both fail with the edge named
- [ ] Follows the existing `tests/architecture/` style (rules plus a guard test)
