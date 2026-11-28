# PriceProjectionChart

The ECharts style for every chart, shown on the most demanding one: the Symbol screen's daily price line with per-model low / fair / high **bands** projected from a "today" marker to the end of the sell window, legend toggles, zoom slider, tooltip and a **Chart / Table** toggle.

Encoding:
- **Price**: `chart-price` (foreground ink) 1.5px line, no symbols, ends at today.
- **Today**: dashed vertical `chart-today` line labelled "Today"; the area after it has no price, only projections.
- **Bands**: one per model in its series colour: shaded area between low and high (fill 10% opacity, 1px edges at 60%), **fair** as a dashed line (2px). Each model also has its own dash pattern on the fair line (secondary encoding for colour-blind readers): trend `[6,4]`, Monte Carlo `[2,3]`, record high `[10,3,2,3]`, technical `[4,2]`.
- **Target source** (consensus or the default model): fill 20%, 2px solid edges, 2.5px fair line, drawn on top, legend name suffixed "(target)", and an end label with the high: "High € 104,80". When the target is one of the four models, that model's band gets this style instead of an extra band.
- **Legend**: top, one entry per model; clicking toggles the band (the price and target stay). Toggled-off entries grey out.
- **Zoom**: `dataZoom` slider under the plot plus mouse-wheel/drag zoom inside; presets live in the SegmentedControl above, not in the chart.
- **Tooltip**: axis crosshair; date in app format; price; then each visible model's low / fair / high.
- **Table alternative** (Q9): every chart card has the Chart / Table SegmentedControl. Table shows the same numbers: targets per model at the window end, then the price history (paginated).

Consumer provides: series data from the API (dates ISO, values as decimal strings converted once for plotting), the target-source id, the window end date. The theme object is in the Implementation section.
