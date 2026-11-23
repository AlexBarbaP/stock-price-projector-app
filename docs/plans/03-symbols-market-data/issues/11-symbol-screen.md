# 11: Basic Symbol screen: header, quote, price chart with zoom, backfilling and stale states

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** The `/symbols/$symbolId` route built to design D04: header with name, ISIN, exchange, ticker, the delayed quote and `DataAgeBadge`; `POST /symbols/{id}/quote/refresh` on open; a `PriceChart` component wrapping `echarts` directly (dependency named in Grill Decision 17; loaded lazily so the route stays fast) with a zoom slider and range presets over the full history from `GET /symbols/{id}/prices`; the "Loading full price history…" backfilling state (polls until `complete`), the stale-data warning ("Market data unavailable — showing prices from …") and clear space below the chart for spec 08.

**Blocked by:** 10, 05

**Status:** open

- [ ] Vitest + Testing Library (generated client and the chart wrapper mocked where canvas is unavailable): header fields, quote and badge; refresh called once on open; backfilling state shown then replaced by the chart; stale warning when the API flags stale.
- [ ] The chart uses the canvas renderer with dataZoom (slider and inside) and range presets (1Y, 5Y, Max); 15 years of daily points render without per-point DOM nodes.
- [ ] The route is usable in under 1 s with 15 years of daily data (one prices request; `echarts` loaded in a lazy chunk).
- [ ] Doc-writer: manual page for the Symbol screen; `code-area-map.md` updated.
