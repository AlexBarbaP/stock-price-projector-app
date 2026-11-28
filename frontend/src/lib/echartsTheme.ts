import { BarChart, LineChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from "echarts/components";
import { registerTheme, use as registerEcharts } from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { formatMoneyWhole } from "./format";
import { cssToken } from "./tokens";

/** The one ECharts theme every chart picks by name (docs/designs/source/design-system/implementation.md). */
export const ETF_THEME = "etfPlanner";

registerEcharts([
  LineChart,
  BarChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
  MarkLineComponent,
  SVGRenderer,
]);

/** A value axis label as whole euros with Dutch grouping ("€ 12.000"); money stays a number only for drawing. */
export const euroAxisLabel = (value: number): string => formatMoneyWhole(String(value));

/** The theme, with every colour and the font read from the CSS tokens when it is built. */
export function etfThemeOptions() {
  const muted = cssToken("muted-foreground");
  const axis = cssToken("chart-axis");
  return {
    color: [1, 2, 3, 4, 5].map((n) => cssToken(`chart-${n}`)),
    backgroundColor: "transparent",
    textStyle: { fontFamily: cssToken("font-sans"), color: muted, fontSize: 12 },
    timeAxis: {
      axisLine: { lineStyle: { color: axis } },
      axisTick: { lineStyle: { color: axis } },
      axisLabel: { color: muted, hideOverlap: true },
      splitLine: { show: false },
    },
    valueAxis: {
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: muted },
      splitLine: { lineStyle: { color: cssToken("chart-grid") } },
    },
    categoryAxis: {
      axisLine: { lineStyle: { color: axis } },
      axisTick: { lineStyle: { color: axis } },
      axisLabel: { color: muted },
    },
    legend: {
      top: 0,
      left: 0,
      icon: "roundRect",
      itemWidth: 14,
      itemHeight: 10,
      itemGap: 16,
      textStyle: { color: cssToken("foreground"), fontSize: 13 },
      inactiveColor: cssToken("chart-zoom"),
    },
    tooltip: {
      backgroundColor: cssToken("popover"),
      borderColor: cssToken("border"),
      borderWidth: 1,
      padding: [8, 12],
      textStyle: { color: cssToken("popover-foreground"), fontSize: 12 },
      extraCssText: "border-radius:8px;font-variant-numeric:tabular-nums;",
      axisPointer: { type: "line", lineStyle: { color: axis, width: 1 } },
    },
    dataZoom: [
      {
        type: "slider",
        borderColor: cssToken("chart-zoom"),
        backgroundColor: cssToken("muted"),
        fillerColor: cssToken("chart-zoom-fill"),
        handleStyle: { color: cssToken("card"), borderColor: axis },
        dataBackground: {
          lineStyle: { color: axis },
          areaStyle: { color: cssToken("chart-grid") },
        },
        textStyle: { color: muted },
      },
    ],
    line: { symbol: "none", lineStyle: { width: 1.5 } },
    bar: { itemStyle: { borderRadius: [4, 4, 0, 0] } },
  };
}

let registered = false;

/** Registers the theme with ECharts, once however many charts mount. */
export function registerEtfTheme(): void {
  if (registered) return;
  registered = true;
  registerTheme(ETF_THEME, etfThemeOptions());
}
