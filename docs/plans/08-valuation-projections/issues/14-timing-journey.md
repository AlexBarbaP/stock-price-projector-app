# 14: P1 projection timing test and E2E journey 2

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md

**What to build:** The P1 timing test (Grill Decision 21): an ordinary pytest test that builds a seeded 30-year fake daily series (about 7,800 weekdays), runs `ProjectSymbol` with in-memory fakes for prices, settings and cache, Max period, 5-year window, all four models, 10,000 Monte Carlo paths, and asserts under 1 s (best of 3, to absorb warm-up), naming the slowest model on failure. Optimise models if needed by vectorising only; results must not change. Expose a helper (fake series + timed call) that specs 09 and 11 extend. E2E journey 2 (one file in `frontend/e2e/`): log in, open a seeded fake symbol, choose a 3-month window, see the suggested period, change the period, see the four models, targets, gauge and label update. If spec 03's seed has no symbol with history, add a fake one with generated prices to the marketdata seed.

**Blocked by:** 06, 07, 08, 10

**Status:** open

- [ ] The timing test passes in `make check` and `make gate` and prints its duration so the gate report can show it
- [ ] Journey 2 passes in `make gate` against the throwaway stack
- [ ] Seed data is fake and passes the fake-identifier guard
- [ ] `docs/manual/` mentions the projection timing check in its gate section
