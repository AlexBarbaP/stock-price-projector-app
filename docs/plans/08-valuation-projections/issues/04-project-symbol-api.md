# 04: ProjectSymbol and SuggestPeriod, projection and suggested-period endpoints

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Shared contract for the model tickets" and "Contracts with other specs" are binding)

**What to build:** The model registry, with stub modules for Monte Carlo, record high and technical indicators (plan contract). Outbound ports `PriceSeriesSource` (adapter over marketdata's published interface; one query per symbol and range), `ValuationSettingsRepository` (in-code defaults for now) and `ProjectionCache` (no-op for now). Use cases `ProjectSymbol` (resolve period and horizon, load the series once, derive the seed and build `numpy.random.default_rng`, run every registered model, consensus, target source, convert to Decimal once via `from_model_float` and the rounding policy, bands and history) and `SuggestPeriod`. Endpoints `GET /api/v1/valuation/symbols/{symbol_id}/projection?period=&from=&to=&window=&window_unit=` and `GET /api/v1/valuation/suggested-period?window=&window_unit=`, typed request and response models, RFC 9457 problems for an unknown symbol, a symbol without prices, and an invalid window or period. `make codegen`.

**Blocked by:** 02, 03

**Status:** open

- [ ] Seam 2 tests of `ProjectSymbol` with a fake `PriceSeriesSource`, fake settings and fake cache: ticket 02's residual example comes back as Decimal 4 dp with score 50; the stubs show "no value" with their reason; the consensus equals the trend channel alone; a `DefaultModel(MONTE_CARLO)` setting falls back with both notices
- [ ] Too-few-data warnings surface per model in the result
- [ ] Bands per model with targets and for the target source (low / fair / high, last price date → window end); history covers exactly the resolved period
- [ ] Same inputs twice give equal results (seed from symbol, period, window, last price date)
- [ ] `SuggestPeriod` and its endpoint: 3 months → 3Y
- [ ] API tests with a real database (price rows inserted through marketdata's own test helper or seed): 200 with four model entries; 404 problem for an unknown symbol; 422 for `window=61&window_unit=months` and for a custom period ending after the last price date; 401 without a session on both endpoints; one price query (N+1 detector)
- [ ] `openapi.json` and the generated client updated by `make codegen`
- [ ] valuation imports marketdata only through `marketdata.application.api` (import-linter passes)
