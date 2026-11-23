# 03: Box 3 estimate for a year: value on 1 January, breakdown, household tax and owner's share

**Spec:** docs/specs/07-box3-tax-estimate.md (Grill Decisions override the body)
**Plan:** docs/plans/07-box3-tax-estimate/plan.md ("The Box 3 rule" and "Contracts with other specs" are binding)

**What to build:**

- the pure `Box3Estimate` domain function (the rule in the plan, in one place);
- the estimate query use case. It takes shares held before 1 January from the projection (ticket 01) and the last close on or before 1 January from Market Data's `adjusted_close_series_batch`, in one call. It adds the year's rates (ticket 02) and returns the value on 1 January, a per-Symbol breakdown (shares, price used and its date, value), the rates used, the base, the household tax and the owner's share;
- `GET /api/v1/box3/estimates/{year}`.

**Blocked by:** 01, 02

**Status:** open

- [ ] Prices come from one `adjusted_close_series_batch` call over the 31 days up to and including 1 January (spec 03); each Symbol's last point and its date are the price used
- [ ] A year without rates returns the value and breakdown with `rates: null`, no tax and the reason "no rates". A held Symbol with no close returns "price missing" and no tax (Grill Decision 8). A year before the first transaction returns value 0
- [ ] Decimal throughout; rounding to 2 dp only at the boundary (ADR 0004). The response marks the result as an estimate
- [ ] Seam (a) tests with fakes, using the hand-worked examples of Grill Decision 12 (made-up rates): €2,726.70; with a partner and 50 %, €1,487.29 household and €743.64 owner's share; an allowance above the value gives 0
- [ ] Seam (c) property tests (Hypothesis): for a generated valid history, the base equals the sum over Symbols of spec 04's holdings on 1 January × the price used (events fed through ticket 01's handlers); the tax and the share are never negative; the share ≤ the household tax
- [ ] The estimate changes after a transaction dated before 1 January is recorded, edited or deleted (and imported, if spec 05 has landed), tested through the handlers
- [ ] Seam (e) API tests: filled estimate, no rates, year out of range (422), the N+1 detector with more than three Symbols, 401 without a session
- [ ] `make codegen` run and committed
- [ ] ADR "Box 3 estimate rule and the fiscal partner split" (including that the formula is one replaceable function, for the reform). Glossary: Box 3 base, Value on 1 January. Manual updated (doc-writer)
