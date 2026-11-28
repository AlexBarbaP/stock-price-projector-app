# ValuationGauge

A horizontal meter of the target source's valuation score from −100 (very cheap) to +100 (very expensive), with the label thresholds marked (default ±33, editable in Settings).

Anatomy: caption with the analysis period, the ValuationBadge, the score in `kpi` style with its sign, a three-zone track (underpriced / on price / overpriced zones in each label's subtle fill with a solid edge), the zone holding the score filled solid, a dark marker at the score, a scale with −100, threshold values, 0, +100, and the end words "Very cheap" / "Very expensive".

Rules: zone widths follow the configured thresholds (from the API); the badge text always accompanies the colour; `role="meter"` with `aria-valuetext` like "+47, overpriced". Built as plain HTML/CSS (no chart library) so it renders instantly.

Consumer provides: score, label, lower and upper thresholds, period name.
