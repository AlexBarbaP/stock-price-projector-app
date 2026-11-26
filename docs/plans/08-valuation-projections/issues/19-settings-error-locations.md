# 08-19 Settings form shows whole-document errors with readable field labels (fix-forward)

Fix-forward from the cleanup milestone review (`.backlog/08/reviews/Mcleanup.md`, F1 MUST-FIX), plus F2 and F4.

## Problem

Since 08-17 the settings PUT answers whole-document rule errors with `loc` `["body","weights"]`, `["body","thresholds"]`, `["body","period_rule"]` or `["body","min_points",<model>]` (see `backend/src/app/valuation/adapters/inbound/settings_http.py`). The 08-18 form test mocks `loc: ["body"]` instead, and the form shows the raw key as a prefix ("period rule: …"). The manual contradicts itself (valuation.md says both "plain message" and "points at a field").

## What to do

- Frontend: use the real `loc` shapes in `ValuationSection.test.tsx`; show these errors next to the section they belong to (weights, thresholds, period steps, minimum points) or, where no field fits, as a readable message with a human label (e.g. "Suggested period: …"), never the raw key. Keep `loc: ["body"]` handled as a plain message.
- F2: bump `RESULT_VERSION` in `backend/src/app/valuation/domain/projection_cache.py` (08-16 changed the trend channel's σ=0 score), with the existing version test updated.
- F4: fix the stale comment at `backend/src/app/valuation/domain/gbm.py:19-20` (the 50,000 cap is the model's; `MAX_PATHS` here is `simulate_gbm`'s 100,000).

## Acceptance criteria

- Vitest tests with each real `loc` shape show a readable message in the right place; no raw key prefix.
- `RESULT_VERSION` bumped; `make check` passes.
- The doc-writer aligns docs/manual/valuation.md (one description of where these errors appear).
