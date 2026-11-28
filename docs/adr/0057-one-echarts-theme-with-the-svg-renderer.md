# 0057. One ECharts theme, registered once, with the SVG renderer

- **Status:** accepted
- **Date:** 2026-11-28

## Context

[ADR 0035](0035-echarts-for-price-charts.md) chose the canvas renderer and let each chart register the ECharts parts it needs. Spec 14 makes the designs the source of truth ([ADR 0056](0056-designs-are-the-source-of-truth-for-the-ui.md)): every chart must look the same and read colours, fonts and axis style from the design tokens. Per-chart registration and options would drift, and canvas cannot resolve CSS variables.

## Decision

`frontend/src/lib/echartsTheme.ts` registers, once, every ECharts chart, component and the `SVGRenderer`, and the theme `etfPlanner` built from the design tokens (`cssToken`). `useEchart` initialises every chart with that theme and the SVG renderer. Charts register nothing themselves and set only what is specific to them (series, axes, layout). Euro axes use `euroAxisLabel` (whole euros, Dutch grouping). This replaces the canvas choice of ADR 0035; its lazy loading, direct wrapping and "reuse this dependency" rules stand.

## Consequences

- One place changes the look of all charts; a new chart gets the theme by using `useEchart`.
- SVG creates a node per point. The price chart (up to about 15 years of daily closes) uses `lttb` sampling and stays usable, but a much denser chart would need a re-check.
- The theme draws lines without markers; a series that can have a single point sets `showSymbol` itself (Longevity).
- jsdom still cannot draw; tests mock the chart wrapper or assert the options.
