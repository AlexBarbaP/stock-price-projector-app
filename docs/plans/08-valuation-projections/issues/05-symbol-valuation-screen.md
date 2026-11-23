# 05: Symbol screen: window and period controls, chart bands, comparison table, gauge, notice

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md

**What to build:** Extend spec 03's Symbol screen to the D08 design (artifact linked in `docs/specs/D08-symbol-valuation.md`): "Sell within" number + unit with presets 1M, 3M, 6M, 1Y, 2Y, 5Y; analysis period presets 6M…Max and custom dates, with "Suggested for a … window: …" from the suggested-period endpoint and an override; a summary strip (gauge −100…+100 with the thresholds, label, suggested limit sell price = the target source's high with the window end date, fair and low, the target source's name); an ECharts price chart with per-model bands (shaded low–high, dashed fair), legend toggles, the target source emphasised, and a "Show as table" alternative; the comparison table (Model, Low, Fair, High, Score; Monte Carlo "—" score and "Chance to touch high"; "No value" with the reason; a final emphasised target-source row); warnings (too few data, fallback notice, stale data); the advice notice "Estimates based on historical prices, not investment advice." TanStack Query keys follow the API inputs; skeletons only on the affected parts while recalculating. Every value comes from the API; no calculations in the UI.

**Blocked by:** 04

**Status:** open

- [ ] Vitest + Testing Library with mocked generated-client responses: choosing 3 months shows "Suggested: 3Y" and selects it; picking 5Y overrides it; changing the window requests the projection with the new query key and no page reload
- [ ] Table rows render values, "No value" with the reason, Monte Carlo's touch chance, and the target-source row last
- [ ] The fallback notice and too-few-data warning render from the API's notices and warnings; the stale-data badge from `data_age`
- [ ] The gauge shows the target source's score and label; toggling a model in the legend hides its band; "Show as table" lists the band values
- [ ] The advice notice is always visible
- [ ] Any deviation from the D08 design is recorded as a decision (`backlog_report.py decision`)
- [ ] `docs/manual/` gets a Symbol valuation page (controls, models, gauge, notice); `code-area-map.md` updated
