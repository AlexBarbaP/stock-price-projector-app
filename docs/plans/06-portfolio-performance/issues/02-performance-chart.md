# 02: Performance section on the Wallet: chart, zoom, tooltip, table, empty state

**Spec:** docs/specs/06-portfolio-performance.md (Grill Decisions override the body)
**Plan:** docs/plans/06-portfolio-performance/plan.md

**What to build:** the performance section at the top of the Wallet, following the approved D07 design (https://claude.ai/artifact/TjQNhHWQXAmmVEHoFXSCpS). It has:

- an ECharts line chart with two series, "Portfolio value" and "Net invested";
- a zoom slider;
- a tooltip showing the date, both values, and the difference in € and % (from the API);
- a "Show as table" toggle that switches to a client-paginated Date / Value / Net invested table;
- the data-age badge when prices are stale;
- the empty state "No transactions yet", pointing to manual entry and Import.

It uses only the generated client, and the UI does no maths.

**Blocked by:** 01

**Status:** open

- [ ] The chart renders the whole series with canvas rendering and a zoom slider. The tooltip shows the exact values from the API
- [ ] The table shows the same points as the chart's data, paged on the client
- [ ] The data-age badge (spec 03 component) shows when the latest price is stale. Symbols with missing prices are named
- [ ] Empty state with links to add a transaction and to Import
- [ ] The performance query is invalidated after transaction add, edit and delete (spec 04 mutations). If spec 05's import confirm exists, it is invalidated there too
- [ ] Component tests (Vitest + Testing Library, generated client mocked, synthetic data): the table points equal the chart data, the empty state, the stale badge
- [ ] Manual (Wallet page) and `code-area-map.md` updated (doc-writer)
