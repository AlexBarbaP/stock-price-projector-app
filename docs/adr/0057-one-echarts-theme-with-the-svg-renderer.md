# 0057. One ECharts theme, registered once, with the SVG renderer

- **Status:** accepted
- **Date:** 2026-11-28

## Context

[ADR 0035](0035-echarts-for-price-charts.md) chose the canvas renderer and let each chart register the ECharts parts it needs. Spec 14 makes the designs the source of truth ([ADR 0056](0056-designs-are-the-source-of-truth-for-the-ui.md)): every chart must look the same and read colours, fonts and axis style from the design tokens. Per-chart registration and options would drift, and canvas cannot resolve CSS variables.

## Decision

`frontend/src/lib/echartsTheme.ts` registers, once, every ECharts chart, component and the `SVGRenderer`, and the theme `etfPlanner` built from the design tokens (`cssToken`). `useEchart` initialises every chart with that theme and the SVG renderer. Charts register nothing themselves and set only what is specific to them (series, axes, layout). Price axes use `priceAxisLabel` (the price format, 2 to 4 decimals); only portfolio-value axes use `euroAxisLabel` (whole euros, Dutch grouping). This replaces the canvas choice of ADR 0035; its lazy loading, direct wrapping and "reuse this dependency" rules stand.

## Consequences

- One place changes the look of all charts; a new chart gets the theme by using `useEchart`.
- SVG creates a node per point. The price chart (up to about 15 years of daily closes) uses `lttb` sampling and stays usable, but a much denser chart would need a re-check.
- The theme draws lines without markers; a series that can have a single point sets `showSymbol` itself (Longevity).
- jsdom still cannot draw; tests mock the chart wrapper or assert the options.

## Update 2026-11-28: price axes use the price format

Whole-euro labels collapsed narrow price ranges (29.5 to 30.5 all read "€ 30"). Price axes (Symbol price chart, valuation projection) now use `priceAxisLabel` (`formatPrice`, 2 to 4 decimals, so "€ 3.940,00"). Whole euros stay on portfolio-value axes (Performance, withdrawal baseline) via `euroAxisLabel`. The decision is otherwise unchanged.

## Update 2026-11-29: the theme's dataZoom is one object

ECharts merges the theme's `dataZoom` into each zoom component's option, so an array in the theme styled nothing. The theme now holds one object (slider look: height, colours, no detail text); each chart adds its own `{ type: "inside" }` and `{ type: "slider" }`. The recipe in `docs/designs/source/design-system/implementation.md` is corrected the same way. The decision is otherwise unchanged.

## Update 2026-11-29: CustomChart in the one list, compact money axis for Longevity

`CustomChart` (the Longevity fan chart's 10th to 90th band is a custom polygon series, so the frontend subtracts no percentiles) is registered in the single registration list in `lib/echartsTheme.ts`, not inside the lazy chart; a first attempt registered it in `LongevityChart` and was rejected in review. The Longevity value axis uses a third axis format, `formatMoneyCompact` ("€ 200k", "€ 1.500k"; plain whole euros below 1.000), because its range runs from a few thousand to millions. Price axes keep `priceAxisLabel`; the other portfolio-value axes keep `euroAxisLabel`. The decision is otherwise unchanged.
