# 04: pytest-randomly installed, off by default

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:**
- Add pytest-randomly as a backend dev dependency. The owner approved it in the grill (Grill Decision 13); record that with `backlog_report.py decision` instead of raising a dependency hard stop.
- Add `-p no:randomly` to the pytest `addopts`, so `make check` and every normal run keep the file order.
- The gate switches it on through the owner's patch 04, after this lands (plan Contracts).

**Blocked by:** —

**Status:** open

- [ ] `uv run pytest` runs in file order, with no randomly header line
- [ ] `uv run pytest -p randomly -p no:cacheprovider --randomly-seed=1 tests/architecture` runs, which shows the plugin can be enabled
- [ ] Doc-writer: ADR 0007 update and the CLAUDE.md `make gate` row describe random order at the gate with a recorded seed and replay command, effective once the owner's gate patch is applied
