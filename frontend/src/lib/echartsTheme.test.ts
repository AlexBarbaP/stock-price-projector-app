import { vi } from "vitest";

const registerTheme = vi.fn();
const use = vi.fn();
const CustomChart = { name: "CustomChart" };
vi.mock("echarts/core", () => ({ init: vi.fn(), use, registerTheme }));
vi.mock("echarts/charts", () => ({ LineChart: {}, BarChart: {}, CustomChart }));
vi.mock("echarts/components", () => ({
  GridComponent: {},
  TooltipComponent: {},
  LegendComponent: {},
  DataZoomComponent: {},
  MarkAreaComponent: {},
  MarkLineComponent: {},
  MarkPointComponent: {},
}));
vi.mock("echarts/renderers", () => ({ SVGRenderer: {} }));

const { ETF_THEME, registerEtfTheme, euroAxisLabel, priceAxisLabel, etfThemeOptions } =
  await import("./echartsTheme");

// Taken at import: the mocks are cleared between tests.
const registered = use.mock.calls[0]?.[0];

afterEach(() => {
  document.documentElement.removeAttribute("style");
});

describe("chart registration", () => {
  it("registers the custom series here, once, so no chart registers parts itself", () => {
    expect(registered).toContain(CustomChart);
  });
});

describe("registerEtfTheme", () => {
  it("registers the theme once under its name, however often it is asked", () => {
    registerEtfTheme();
    registerEtfTheme();
    expect(registerTheme).toHaveBeenCalledTimes(1);
    expect(registerTheme.mock.calls[0]?.[0]).toBe(ETF_THEME);
  });
});

describe("etfThemeOptions", () => {
  it("takes colours and fonts from the design tokens", () => {
    const root = document.documentElement.style;
    root.setProperty("--chart-1", "#111111");
    root.setProperty("--chart-axis", "#222222");
    root.setProperty("--chart-grid", "#333333");
    root.setProperty("--muted-foreground", "#444444");
    root.setProperty("--font-sans", '"IBM Plex Sans", sans-serif');
    const theme = etfThemeOptions();
    expect(theme.color[0]).toBe("#111111");
    expect(theme.textStyle.fontFamily).toBe('"IBM Plex Sans", sans-serif');
    expect(theme.textStyle.color).toBe("#444444");
    expect(theme.valueAxis.axisLabel.color).toBe("#444444");
    expect(theme.valueAxis.splitLine.lineStyle.color).toBe("#333333");
    expect(theme.categoryAxis.axisLine.lineStyle.color).toBe("#222222");
  });
});

describe("etfThemeOptions recipe", () => {
  it("follows the design recipe for tooltip, zoom and the line default", () => {
    document.documentElement.style.setProperty("--shadow-md", "0 4px 12px red");
    const theme = etfThemeOptions();
    expect(theme.tooltip.trigger).toBe("axis");
    expect(theme.tooltip.extraCssText).toContain("box-shadow:0 4px 12px red;");
    // An object, not an array: ECharts merges it into every zoom component (see the render test).
    expect(theme.dataZoom).toMatchObject({ height: 28, bottom: 16, moveHandleSize: 0 });
    expect(theme.line.symbol).toBe("none");
  });
});

describe("euroAxisLabel", () => {
  it("writes an axis value as euros with Dutch grouping", () => {
    expect(euroAxisLabel(12000).replaceAll("\u00a0", " ")).toBe("€ 12.000");
  });
});

describe("priceAxisLabel", () => {
  it("keeps narrow-range price ticks distinct", () => {
    const labels = [29.5, 29.75, 30, 30.25, 30.5].map((v) =>
      priceAxisLabel(v).replaceAll("\u00a0", " "),
    );
    expect(new Set(labels).size).toBe(5);
    expect(labels[0]).toBe("€ 29,50");
    expect(labels[3]).toBe("€ 30,25");
  });

  it("leaves whole-euro labels to the portfolio-value axes", () => {
    expect(euroAxisLabel(30.25).replaceAll("\u00a0", " ")).toBe("€ 30");
  });
});
