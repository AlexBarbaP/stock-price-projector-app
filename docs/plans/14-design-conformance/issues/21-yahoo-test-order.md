# 21: Yahoo provider tests independent of test order

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Gate failure:** M1 gate on main 3b4d5d3, random order seed 523127494 (gate-report.md in the main checkout). Log: /private/tmp/claude-501/-Users-alexbarba-projects-stock-price-projector-app/cc7e8f7f-2190-4062-b113-dfeae9306bd3/scratchpad/gate-14-M1.log

**What to build:** `tests/marketdata/test_yahoo_provider.py::test_search_by_name_returns_only_listings_that_carry_an_isin` fails (`found == []`, plus a teardown error) whenever another test in the same file runs before it, for example `test_a_listing_of_another_share_class_is_left_out` or `test_resolve_refuses_a_ticker_listed_under_another_isin`. It passes in file order. Reproduce: `cd backend && uv run pytest -p randomly --randomly-seed=523127494 tests/marketdata/test_yahoo_provider.py`.

Find the shared state that leaks between tests (likely the yfinance client's cookie/crumb or response cache, or a module-level session in the Yahoo adapter) and isolate it per test (fixture reset or adapter construction), so each cassette plays the same requests in any order. Do not re-record cassettes against the live network unless the leak cannot be fixed otherwise; no new host or dependency. Fix the cause, not the test's expectation.

**Blocked by:** None

**Status:** open

- [ ] The seed above passes for the whole file, and so do at least five other random seeds
- [ ] A regression check: the failing pair (another test, then the search test) passes in that order
- [ ] Mutation check: reintroducing the leak makes the pair fail
- [ ] Full `make check` green
