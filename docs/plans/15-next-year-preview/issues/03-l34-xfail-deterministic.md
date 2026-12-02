# 03: L34 race reproduction independent of test order

**Spec:** docs/specs/15-next-year-preview.md (the gate must pass for M1 to close)
**Source:** M1 gate failure, `.backlog/15/gate-report-M1.md` and `.backlog/15/gate-M1.log` (seed 583151998); also failed on the 15-02 task gate (seed 1060211214). Passed with seeds 301823779, 328625174.

**What is wrong:** `backend/tests/withdrawal/test_record_sale_api.py::test_a_transaction_recorded_handler_winning_the_year_lock_still_leaves_the_sale_stored` is `xfail(strict=True)` and pins the open L34 race (spec 14 leftover; needs an owner ADR 0052 decision). Under some random test orders the race does not happen, the test XPASSes and `make gate` fails before Playwright runs.

**What to build:**
- Find why the outcome depends on test order (shared state, dispatcher timing, which handler takes the year lock first, a fixture leaking between tests). Reproduce with `cd backend && uv run pytest -p randomly --randomly-seed=583151998` and with the test alone.
- Make the reproduction deterministic so the test fails (as xfail) in every order: force the handler to win the year lock in the test itself, rather than relying on timing. The production code and the L34 behaviour must not change; the L34 fix stays an owner decision.
- Only if a deterministic reproduction is impossible without changing production code: keep the test, make the xfail non-strict, and say why in the reason. Record that choice with `backlog_report.py decision 15 --task 03 ...`.

**Acceptance:**
- The test xfails under seeds 583151998, 1060211214, 301823779 and in file order (`make check`).
- No production code change; no other test weakened.
- `make check` green.
