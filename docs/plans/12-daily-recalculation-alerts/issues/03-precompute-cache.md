# 03: Precompute the sell-window presets with accuracy, prune, rerun on settings change

**Spec:** docs/specs/12-daily-recalculation-alerts.md (Grill Decisions override the body)
**Plan:** docs/plans/12-daily-recalculation-alerts/plan.md ("Contracts with other specs" is binding)

**What to build:** The hybrid-cache fill. In the `DailyPricesUpdated` handler from 02, on `is_latest` only, `valuation` precomputes for every listed symbol each sell-window preset the Symbol screen offers (one source, spec 08) with its suggested period: all models, the target source and accuracy (spec 09), written through the cache repository under the same key a live projection uses. Then it deletes that symbol's cache entries with an older last price date. `ValuationsRecalculated` is published after the precompute, so the plan reads warm 1-month targets. `valuation` also handles its own `ValuationSettingsChanged`: it reruns label recalculation (02's rule) and precompute for each symbol's latest price date, and publishes `ValuationsRecalculated` with `is_latest: true` and source `settings` (Grill Decisions 5, 11).

**Blocked by:** 02

**Status:** open

- [ ] Seam 1: after a latest-day `DailyPricesUpdated`, a projection request for each preset window and its suggested period is served from the cache (no model run, asserted through a counting fake model port or the cache-hit flag the result carries, not internal calls) and includes accuracy.
- [ ] Seam 1: a non-latest catch-up day writes no cache entries.
- [ ] Seam 1: after the next day's run, entries keyed on the older price date are gone for that symbol and other symbols' entries are untouched.
- [ ] Seam 1: changing a model parameter makes the next projection miss the old entries; the settings rerun fills new ones and a label flipped by new thresholds raises one notification.
- [ ] The precompute reads each symbol's series once (one batch query per distinct period, or one longest-period query sliced in memory); N+1 detector on the drain.
- [ ] Precompute for the seeded symbols finishes inside the handler without holding a request (no request path calls it).
