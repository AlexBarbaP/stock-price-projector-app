# 05: Accuracy column in the comparison table and journey 2 extension

**Spec:** docs/specs/09-model-accuracy.md (Grill Decisions override the body)
**Plan:** docs/plans/09-model-accuracy/plan.md

**What to build:** The D08 comparison table gains Hit rate, Median error (signed, % with one decimal; median absolute error in a tooltip) and Samples, for every model row and the target-source row; "n/a" with the reason and "Not enough history" (with the sample count) states; an info tooltip explaining hit rate and median error; skeletons while recalculating. Values only from the API. E2E journey 2 asserts the Accuracy column shows values after changing period and window.

**Blocked by:** 04

**Status:** open

- [ ] Vitest with mocked client responses: measured values render as "66.7 %" and "−2.8 %" with the absolute error in the tooltip; `not_applicable` shows "n/a"; `not_enough_history` shows "Not enough history (3)"; the target-source row has accuracy
- [ ] Changing the window refetches with the new query key and updates the column without reload
- [ ] The advice notice stays visible
- [ ] Journey 2 (from 08) extended and passing in `make gate`
- [ ] `docs/manual/` Symbol valuation page explains hit rate, median error and samples; `code-area-map.md` updated
