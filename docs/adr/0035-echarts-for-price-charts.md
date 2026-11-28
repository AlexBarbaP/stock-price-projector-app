# 0035. ECharts for price charts, wrapped directly and loaded lazily

- **Status:** accepted (the canvas renderer and per-chart registration are replaced by [ADR 0057](0057-one-echarts-theme-with-the-svg-renderer.md))
- **Date:** 2026-11-24

## Context

The Symbol screen ([spec 03](../specs/03-symbols-market-data.md), Grill Decision 17) plots up to 15 years of daily closes with zoom, and spec 08 adds projections to the same chart. SVG or DOM charts create a node per point and get slow at thousands of points. `echarts` is a new frontend dependency; the owner approved it at the hard stop (03-1).

## Decision

Use `echarts` (pinned exactly, 6.1.0) with the canvas renderer, importing only the line chart, grid, tooltip, `dataZoom` and canvas modules from `echarts/core`. A small `PriceChart` component wraps it directly, with no React wrapper library. It is loaded with `React.lazy`, so ECharts lands in its own chunk and the main bundle stays small. The chart is presentation only: the API supplies all data and the component only maps a preset to a zoom window.

## Consequences

- Thousands of points render on one canvas with `lttb` sampling; no per-point DOM.
- The ECharts chunk is large (about 179 kB gzip) and downloaded on first opening a Symbol; the main chunk is unaffected.
- Canvas is not available in jsdom, so tests mock the chart wrapper or the `echarts` module.
- Later charts (specs 06 and 08) should reuse this dependency and registration pattern rather than add another chart library.
