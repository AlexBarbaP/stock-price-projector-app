# 12: Label board, RefreshValuationLabels, labels endpoint, published interface

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Contracts with other specs" is binding)

**What to build:** The `ValuationLabelBoard` aggregate (one per installation): per symbol the label, score, period and last price date for the 1-month window with its suggested period. Additive migration for its table. Command `RefreshValuationLabels(symbol_ids)`: one batch close load, the target source per symbol, update the board, save in one statement; it **publishes no event** (Grill Decision 15). Handlers: marketdata `PricesUpdated` → refresh that symbol; `ValuationSettingsChanged` → refresh every added symbol (inbox for idempotency). Read closes with spec 03's `MarketdataApi.adjusted_close_series_batch` and the added symbols with `MarketdataApi.added_symbol_ids()`; do not change `marketdata`. Define `ValuationLabelChanged` (payload as in the plan) in `app.valuation.application.api` for spec 12 to publish; 08 never publishes it. Published methods `window_valuations` and `current_labels` as in the plan (the board refresh reuses `window_valuations` with `SellWindow.months(1)`). `GET /api/v1/valuation/labels` (cursor-paginated, maximum page size; each item carries the symbol's name for the Dashboard). `make codegen`.

**Blocked by:** 09

**Status:** open

- [ ] Domain: a refresh changing one symbol's label updates only that entry; a symbol's first label is stored; the aggregate raises no events
- [ ] `RefreshValuationLabels` for 5 symbols under `query_budget()`: one price query, one save
- [ ] `window_valuations` for 5 symbols and `SellWindow.months(1)`: period 1Y on every item, one price query, `high_target` as `Money` in EUR at 4 dp; a default model without value falls back with the notice
- [ ] `WindowValuations.thresholds` is the stored `LabelThresholds`: with defaults `thresholds.classify(34)` is overpriced, and it follows a thresholds change
- [ ] Handlers: a `PricesUpdated` event refreshes that symbol's entry; a redelivered event is a no-op; a settings change refreshes all
- [ ] Projections and refreshes leave no `ValuationLabelChanged` row in the outbox (asserted)
- [ ] API: the labels list is paginated; 401 without a session; no N+1
- [ ] Glossary (Label board), `docs/context-map.md` (`PricesUpdated` → valuation; `ValuationLabelChanged` published by 12) updated; ADR "Label board and who announces label changes" added to the index
